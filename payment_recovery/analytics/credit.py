"""Current credit positions with complete native source visibility.

The ERPNext exposure helper uses trusted SQL. Before invoking it, prove native
read access to every contributing parent and ledger voucher, including invoices
that bill delivery items. Fail closed on partial sources or overflow. This view
never reconstructs historical policy or returns private decision reasons.
"""
from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import today

from payment_recovery.analytics import collections, metrics
from payment_recovery.credit import exposure, hold, temporary
from payment_recovery.credit.profile import classify_customer
from payment_recovery.customer360 import ledger
from payment_recovery.security.policies import require

MONEY_FIELDS = ('financial_outstanding', 'sales_order_exposure', 'delivery_exposure',
    'total_credit_exposure', 'permanent_approved_limit', 'temporary_additional_limit',
    'effective_approved_limit', 'available_credit', 'excess_credit')


def complete_sources(doctype, query, fields):
    """No totals over a secretly filtered subset of trusted helper input."""
    expected = collections.bounded(doctype, query, ['name'], trusted=True)
    rows = collections.bounded(doctype, query, fields)
    if {row.name for row in expected} != {row.name for row in rows}:
        collections.deny()
    return rows


def verify_financial_sources(company, customers):
    for dt, required in {
        'GL Entry': {'debit', 'credit', 'company', 'party', 'party_type', 'account', 'is_cancelled'},
        'Sales Order': {'customer', 'company', 'base_grand_total', 'per_billed', 'status'},
        'Delivery Note': {'customer', 'company', 'base_net_total', 'base_grand_total', 'status'},
    }.items():
        if not ledger.fields_readable(dt, required):
            collections.deny()
    if not customers:
        for dt in ('GL Entry', 'Sales Order', 'Delivery Note', 'Sales Invoice'):
            if not frappe.has_permission(dt, 'read', ignore_share_permissions=True):
                collections.deny()
        return
    entries = complete_sources('GL Entry', dict(company=company, party_type='Customer',
        party=['in', customers], is_cancelled=0), ['name', 'account', 'party', 'voucher_type', 'voucher_no'])
    voucher_cache = {}
    for row in entries:
        dt, name = row.voucher_type, row.voucher_no
        if dt not in ('Payment Entry', 'Journal Entry', 'Sales Invoice'):
            frappe.throw(_('Unsupported credit ledger voucher requires review.'))
        if (dt, name) not in voucher_cache:
            doc = frappe.get_doc(dt, name)
            if not frappe.has_permission(dt, 'read', doc=doc, ignore_share_permissions=True):
                collections.deny()
            if doc.company != company or doc.docstatus != 1:
                collections.deny()
            required = {'company', 'posting_date'}
            if dt == 'Sales Invoice':
                required.add('customer')
            elif dt == 'Payment Entry':
                required.update({'party_type', 'party'})
            else:
                meta = frappe.get_meta(dt)
                # Frappe's scalar field list deliberately omits Table fields.
                # Check the table's actual permlevel and its child scalar fields.
                if (meta.get_field('accounts').permlevel not in meta.get_permlevel_access('read', user=frappe.session.user)
                        or not ledger.fields_readable('Journal Entry Account',
                            {'account', 'party_type', 'party'}, parenttype=dt)):
                    collections.deny()
            if not ledger.fields_readable(dt, required):
                collections.deny()
            voucher_cache[dt, name] = doc
        doc = voucher_cache[dt, name]
        if dt == 'Sales Invoice' and doc.customer != row.party:
            collections.deny()
        if dt == 'Payment Entry' and (doc.party_type != 'Customer' or doc.party != row.party):
            collections.deny()
        if dt == 'Journal Entry' and not any(item.account == row.account and
                item.party_type == 'Customer' and item.party == row.party for item in doc.accounts):
            collections.deny()
    complete_sources('Sales Order', dict(company=company, customer=['in', customers],
        docstatus=1, per_billed=['<', 100], status=['!=', 'Closed']), ['name'])
    deliveries = complete_sources('Delivery Note', dict(company=company, customer=['in', customers],
        docstatus=1, status=['not in', ['Closed', 'Stopped']]), ['name', 'customer'])
    if deliveries:
        for dt, parenttype, required in (
            ('Delivery Note Item', 'Delivery Note', {'amount', 'against_sales_order', 'against_sales_invoice'}),
            ('Sales Invoice Item', 'Sales Invoice', {'amount', 'dn_detail'}),
        ):
            if not ledger.fields_readable(dt, required, parenttype=parenttype):
                collections.deny()
        delivery_customers = {row.name: row.customer for row in deliveries}
        # Child facts are bounded and their parent documents were authorized.
        items = collections.bounded('Delivery Note Item',
            {'parent': ['in', [row.name for row in deliveries]], 'parenttype': 'Delivery Note'},
            ['name', 'parent', 'against_sales_order', 'against_sales_invoice'], trusted=True)
        items = [row for row in items if not row.against_sales_order and not row.against_sales_invoice]
        if items:
            billed = collections.bounded('Sales Invoice Item',
                {'dn_detail': ['in', [row.name for row in items]], 'docstatus': 1},
                ['name', 'parent', 'parenttype', 'dn_detail'], trusted=True)
            item_customers = {row.name: delivery_customers[row.parent] for row in items}
            for row in billed:
                if row.parenttype != 'Sales Invoice' or not frappe.has_permission(
                        'Sales Invoice', 'read', doc=row.parent, ignore_share_permissions=True):
                    collections.deny()
                invoice = frappe.get_doc('Sales Invoice', row.parent)
                if invoice.company != company or invoice.customer != item_customers[row.dn_detail] or invoice.docstatus != 1:
                    collections.deny()


def records(settings, accounts, filters, currency):
    require('view_company_customers')
    if str(filters.as_of) != today():
        frappe.throw(_('Current credit positions require today as the as-of date.'))
    accounts = [row for row in accounts if not filters.officer or row.assigned_user == filters.officer]
    if len(accounts) > 100:
        frappe.throw(_('Current credit report is limited to 100 accounts. Refine customer or priority filters.'))
    customers = sorted(row.customer for row in accounts)
    verify_financial_sources(settings.company, customers)
    decisions = {}
    specs = {
        'Credit Limit Request': ['requested_limit', 'decided_on'],
        'Temporary Credit Request': ['request_status', 'permanent_approval', 'additional_limit', 'valid_from', 'valid_until'],
        'Credit Hold Request': ['requested_action', 'review_date', 'decided_on'],
    }
    for dt, fields in specs.items():
        rows = complete_sources(dt, dict(company=settings.company, customer=['in', customers],
            request_status='Approved'), ['name', 'customer', 'currency', *fields]) if customers else collections.bounded(
                dt, {'name': ['in', []]}, ['name'])
        grouped = defaultdict(list)
        for row in rows:
            if row.currency != currency:
                collections.deny()
            grouped[row.customer].append(row)
        decisions[dt] = grouped
    result = []
    for account in accounts:
        classification = classify_customer(account.customer, settings)
        eligible = classification['classification'] == 'Commercial' and not classification['disabled']
        doc = frappe.get_doc('Customer', account.customer)
        if doc.default_currency not in (None, '', currency):
            frappe.throw(_('Foreign currency credit positions require review.'))
        # Existing helper retains ERPNext's current GL/order/delivery semantics.
        position = exposure.calculate_customer_exposure(account.customer, settings)
        approvals = decisions['Credit Limit Request'][account.customer]
        permanent = max(approvals, key=lambda row: (str(row.decided_on or ''), row.name), default=None)
        facilities = decisions['Temporary Credit Request'][account.customer]
        active = temporary.resolve_active_facility(facilities, permanent, filters.as_of) if eligible else None
        holds = decisions['Credit Hold Request'][account.customer]
        latest = max(holds, key=lambda row: (str(row.decided_on or ''), row.name), default=None)
        held = hold.is_held(latest)
        base = metrics.positive(permanent.requested_limit) if eligible and permanent else None
        additional = metrics.positive(active.additional_limit) if active else metrics.ZERO
        effective = base + additional if base is not None else None
        amount = metrics.money(position['total_credit_exposure'])
        available = max(metrics.ZERO, effective - amount) if effective is not None else None
        excess = max(metrics.ZERO, amount - effective) if effective is not None else None
        status = ('Excluded' if classification['classification'] != 'Commercial' else
            'Disabled' if classification['disabled'] else 'On Hold' if held else
            'Not Configured' if effective is None else 'Over Limit' if amount > effective else
            'Limit Reached' if amount == effective else
            'Near Limit' if amount >= effective * metrics.money('0.80') else 'Within Limit')
        if filters.status and status != filters.status:
            continue
        row = dict(reference=account.name, source_doctype='Customer Recovery Account',
            customer=account.customer, officer=account.assigned_user or 'Unassigned', status=status,
            currency=currency, credit_hold=held, hold_review_date=latest.review_date if held else None,
            hold_review_due=bool(held and latest.review_date and str(latest.review_date) <= today()),
            temporary_expiry=active.valid_until if active else None,
            permanent_approved_limit=base, temporary_additional_limit=additional,
            effective_approved_limit=effective, available_credit=metrics.ZERO if held or not eligible else available,
            excess_credit=excess, utilization_percent=metrics.percent(max(metrics.ZERO, amount), effective) if effective else None)
        for field in MONEY_FIELDS[:4]:
            row[field] = metrics.money(position[field])
        result.append(row)
    return result


def summarize(rows):
    result = dict(record_count=len(rows), held_customers=sum(row['credit_hold'] for row in rows),
        unconfigured_limits=sum(row['effective_approved_limit'] is None for row in rows))
    for field in MONEY_FIELDS:
        result[field] = sum((row[field] for row in rows if row[field] is not None), metrics.ZERO)
    return result
