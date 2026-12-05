"""Current scoped workload with native ERPNext aging at an explicit posting cutoff."""
from collections import defaultdict

from payment_recovery.configuration.scope import authorized_company
import frappe
from frappe import _
from frappe.desk import query_report
from frappe.utils import getdate, today

from payment_recovery.analytics import collections, metrics, policy
from payment_recovery.customer360 import aging
from payment_recovery.forecasting import engine
from payment_recovery.recovery import get_settings
from payment_recovery.security.read_scope import scoped_read

MONEY_FIELDS = ('gross_receivable', 'unallocated_credit', 'net_outstanding',
    'positive_overdue', 'positive_unknown_due', *aging.BUCKETS,
    'promise_remaining', 'overdue_promise_remaining')
COUNT_FIELDS = ('account_count', 'overdue_followups', 'due_followups', 'unscheduled_followups',
    'open_promises', 'overdue_promises')


def native_positions(settings, accounts, filters, currency):
    """One native report run, bounded ledger input, checked voucher/customer pairs.

    The trusted preflight counts only scoped PLE identities; no ledger content is
    returned through that path. Native report and voucher permissions still apply.
    """
    report = query_report.get_report_doc(aging.REPORT_NAME)
    if not frappe.has_permission(report.ref_doctype, 'read', ignore_share_permissions=True):
        collections.deny()
    if not accounts:
        return []
    customers = {row.customer for row in accounts}
    collections.bounded('Payment Ledger Entry', {
        'company': settings.company, 'party_type': 'Customer', 'party': ['in', sorted(customers)],
        'posting_date': ['<=', filters.as_of], 'delinked': 0,
    }, ['name'], trusted=True)
    native_filters = aging.native_filters(settings.company, '', filters.as_of, 'Due Date', 0)
    native_filters['party'] = sorted(customers)
    native_filters['party_account'] = settings.receivable_account
    result = query_report.run(aging.REPORT_NAME, filters=native_filters,
        ignore_prepared_report=True, are_default_filters=False)
    rows, _structure = aging.parse_native_response(result)
    if len(rows) > collections.MAX_FACTS:
        frappe.throw(_('Report source limit exceeded. Refine filters.'))
    account_cache, voucher_caches = {}, defaultdict(dict)
    normalized, seen = [], set()
    for row in rows:
        customer = row.get('party')
        if customer not in customers or row.get('party_account') != settings.receivable_account:
            collections.deny()
        # A journal may contain multiple customers: caches must include customer.
        aging.check_voucher_access(row, settings.company, customer, account_cache, voucher_caches[customer])
        if row.get('currency') != currency or not row.get('posting_date') or getdate(row['posting_date']) > filters.as_of:
            frappe.throw(_('Unexpected native aging currency or posting date.'))
        key = (customer, row['voucher_type'], row['voucher_no'], row['party_account'])
        if key in seen:
            frappe.throw(_('Duplicate native aging position requires review.'))
        seen.add(key)
        item = aging.normalize_row(row, filters.as_of)
        item['customer'] = customer
        normalized.append(item)
    return normalized


def summarize(records):
    return {field: sum((row[field] for row in records), metrics.ZERO if field in MONEY_FIELDS else 0)
            for field in (*MONEY_FIELDS, *COUNT_FIELDS)}


@scoped_read
def run(values=None):
    try:
        filters = policy.parse_filters('portfolio', {} if values is None else values, today=today())
    except ValueError as error:
        frappe.throw(_(str(error)))
    with authorized_company(filters.company):
        settings = get_settings()
        currency = engine.check_access(settings)
        if filters.company and filters.company != settings.company:
            collections.deny()
        accounts = collections.account_scope(settings, filters)
        accounts = [row for row in accounts if (not filters.officer or row.assigned_user == filters.officer)
                    and (not filters.status or row.recovery_status == filters.status)]
        positions = defaultdict(list)
        for row in native_positions(settings, accounts, filters, currency):
            positions[row['customer']].append(row)
        promises = defaultdict(list)
        if accounts:
            rows = collections.bounded('Customer Payment Commitment', {
                'company': settings.company, 'customer': ['in', [row.customer for row in accounts]],
                'commitment_status': ['not in', ['Cancelled', 'Superseded']],
            }, ['name', 'customer', 'company', 'recovery_account', 'promised_date', 'remaining_amount',
                'received_amount', 'promised_amount', 'commitment_currency'])
            account_map = {row.customer: row.name for row in accounts}
            for row in rows:
                if row.recovery_account != account_map[row.customer] or row.commitment_currency != currency:
                    collections.deny()
                if metrics.positive(row.promised_amount) != metrics.positive(row.received_amount) + metrics.positive(row.remaining_amount):
                    frappe.throw(_('Commitment balance requires review.'))
                promises[row.customer].append(row)
        elif not frappe.has_permission('Customer Payment Commitment', 'read', ignore_share_permissions=True):
            collections.deny()
        records = []
        for account in accounts:
            record = dict(reference=account.name, customer=account.customer, officer=account.assigned_user or 'Unassigned',
                status=account.recovery_status, priority=account.priority, currency=currency,
                next_followup_date=account.next_followup_date, account_count=1)
            record.update({field: metrics.ZERO for field in MONEY_FIELDS})
            for row in positions[account.customer]:
                amount = metrics.money(row['outstanding'])
                record['gross_receivable'] += max(metrics.ZERO, amount)
                record['unallocated_credit'] += max(metrics.ZERO, -amount)
                record['net_outstanding'] += amount
                if amount > 0:
                    if row['is_overdue']:
                        record['positive_overdue'] += amount
                    if not row['due_date']:
                        record['positive_unknown_due'] += amount
                    for bucket in aging.BUCKETS:
                        record[bucket] += metrics.money(row['buckets'][bucket])
            due = getdate(account.next_followup_date) if account.next_followup_date else None
            record.update(overdue_followups=int(bool(due and due < filters.as_of)),
                due_followups=int(due == filters.as_of), unscheduled_followups=int(due is None),
                open_promises=0, overdue_promises=0)
            for promise in promises[account.customer]:
                remaining = metrics.positive(promise.remaining_amount)
                if remaining:
                    record['open_promises'] += 1
                    record['promise_remaining'] += remaining
                    if getdate(promise.promised_date) < filters.as_of:
                        record['overdue_promises'] += 1
                        record['overdue_promise_remaining'] += remaining
            records.append(record)
        summary = summarize(records)
        if filters.group_by:
            groups = defaultdict(list)
            for row in records:
                groups[row[filters.group_by]].append(row)
            records = [dict(dimension=key, currency=currency, **summarize(rows)) for key, rows in sorted(groups.items())]
        else:
            records.sort(key=lambda row: (row['customer'], row['reference']))
        return dict(company=settings.company, currency=currency, as_of=str(filters.as_of),
            time_basis=filters.time_basis, group_by=filters.group_by, summary=summary,
            total_rows=len(records), page=filters.page, page_size=filters.page_size,
            records=records[filters.offset:filters.offset + filters.page_size], accounting_writes=0)


@frappe.whitelist(methods=['GET'])
def get_portfolio(filters=None):
    if isinstance(filters, str):
        filters = frappe.parse_json(filters)
    return run(filters)
