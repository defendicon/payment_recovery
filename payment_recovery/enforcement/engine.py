"""Sales lifecycle enforcement; no native controller override or accounting write.

The before hook acquires Customer before native submit/update side effects. The
after hook sees native persisted totals, GL and billing links in the same owner
transaction. Rejection raises so the owner rolls back the entire sales operation.
Do not catch a rejection and commit partially submitted business data.
"""
import hashlib
import json

import frappe
from frappe import _
from frappe.utils import add_days, today, now_datetime

from payment_recovery.credit import approval, hold, temporary
from payment_recovery.enforcement import access, policy
from payment_recovery.enforcement.documents import insert_evidence
from payment_recovery.enforcement.exposure import bounded, current_exposure, lock_customer

FIELDS = {'Sales Order': 'sales_order_mode', 'Delivery Note': 'delivery_note_mode',
          'Sales Invoice': 'sales_invoice_mode'}
SEVERITIES = {'Review': 1, 'Warning': 2, 'High': 3, 'Critical': 4}


def read_policy(company):
    # Deployed source must remain safe until the selected-site schema migration.
    if not frappe.db.table_exists(access.POLICY):
        return None
    rows = frappe.db.sql('''SELECT * FROM `tabRecovery Sales Policy`
        WHERE company=%s LOCK IN SHARE MODE''', (company,), as_dict=True)
    if len(rows) > 1:
        frappe.throw(_('Duplicate sales policies require management review.'))
    return rows[0] if rows else None


def active_policy(doc):
    if doc.doctype not in FIELDS or int(doc.docstatus) != 1:
        return None
    # Cancellation is never hooked. Credit notes/returns reducing exposure remain
    # available during a hold; native return validations still run normally.
    if doc.doctype != 'Sales Order' and doc.get('is_return') and policy.number(doc.base_grand_total) <= 0:
        return None
    config = read_policy(doc.company)
    if not config or config[FIELDS[doc.doctype]] == 'OFF':
        return None
    if config[FIELDS[doc.doctype]] not in policy.MODES:
        frappe.throw(_('Invalid sales policy. Ask management to review configuration.'))
    return config


def before_sales(doc, method=None):
    if active_policy(doc):
        lock_customer(doc.customer)


def facts_for(customer, company, config, *, current=True):
    from payment_recovery.configuration.precision import require_supported_precision
    currency = require_supported_precision(company)
    result = current_exposure(customer, company, current=current)
    result.update(currency=currency, credit_hold=False, effective_approved_limit=None,
                  overdue_receivable=policy.ZERO, broken_promise_amount=policy.ZERO, risk_score=0)
    if config.check_credit_hold:
        result['credit_hold'] = hold.is_held(hold.get_latest_decision(customer, company, locked=current))
    if config.check_approved_limit or config.require_approved_limit:
        permanent = approval.get_latest_approval(customer, company, locked=current)
        rows = bounded('''SELECT name,request_status,permanent_approval,additional_limit,
            valid_from,valid_until,currency FROM `tabTemporary Credit Request`
            WHERE customer=%s AND company=%s AND request_status='Approved' ORDER BY name''', (customer, company), current=current)
        active = temporary.resolve_active_facility(rows, permanent, today())
        if active and active.currency != currency:
            frappe.throw(_('Temporary credit currency requires management review.'))
        if permanent:
            binding = bounded('SELECT name,currency FROM `tabCredit Limit Request` WHERE name=%s', (permanent.name,), current=current)
            if not binding or binding[0].currency != currency:
                frappe.throw(_('Approved credit currency requires management review.'))
            base = policy.number(permanent.requested_limit)
            additional = policy.number(active.additional_limit) if active else policy.ZERO
            if base < 0 or additional < 0:
                frappe.throw(_('Approved credit amounts require management review.'))
            result['effective_approved_limit'] = policy.money(base + additional)
    if config.check_overdue_invoices:
        invoices = bounded('''SELECT name,outstanding_amount,party_account_currency,currency,conversion_rate
            FROM `tabSales Invoice` WHERE customer=%s AND company=%s AND docstatus=1
            AND is_return=0 AND due_date<%s AND outstanding_amount>0 ORDER BY name''',
            (customer, company, add_days(today(), -int(config.overdue_days))), current=current)
        for row in invoices:
            amount = policy.number(row.outstanding_amount)
            if row.party_account_currency != currency:
                if row.party_account_currency != row.currency or policy.number(row.conversion_rate) <= 0:
                    frappe.throw(_('Overdue invoice currency requires management review.'))
                amount *= policy.number(row.conversion_rate)
            result['overdue_receivable'] += amount
    if config.check_broken_promises:
        promises = bounded('''SELECT name,remaining_amount,commitment_currency
            FROM `tabCustomer Payment Commitment` WHERE customer=%s AND company=%s
            AND promised_date<%s AND remaining_amount>0
            AND commitment_status NOT IN ('Cancelled','Superseded','Completed') ORDER BY name''',
            (customer, company, today()), current=current)
        for row in promises:
            if row.commitment_currency not in (None, '', currency):
                frappe.throw(_('Broken promise currency requires management review.'))
            result['broken_promise_amount'] += policy.number(row.remaining_amount)
    if config.check_risk:
        risks = bounded('''SELECT name,severity FROM `tabCredit Risk Register`
            WHERE customer=%s AND company=%s AND risk_status='Open' ORDER BY name''', (customer, company), current=current)
        if any(row.severity not in SEVERITIES for row in risks):
            frappe.throw(_('Risk severity requires management review.'))
        result['risk_score'] = max((SEVERITIES[row.severity] for row in risks), default=0)
    return result


def evaluate(doc, config, *, current=True):
    facts = facts_for(doc.customer, doc.company, config, current=current)
    decision = policy.decide(config[FIELDS[doc.doctype]], facts,
        check_hold=bool(config.check_credit_hold), check_limit=bool(config.check_approved_limit),
        require_limit=bool(config.require_approved_limit),
        overdue_threshold=config.overdue_threshold if config.check_overdue_invoices else None,
        broken_threshold=config.broken_threshold if config.check_broken_promises else None,
        # Threshold semantics are strict >; configured severity is inclusive.
        risk_threshold=SEVERITIES[config.risk_severity] - 1 if config.check_risk else None)
    return facts, decision


def policy_hash(config):
    relevant = {key: value for key, value in config.items()
                if key not in ('modified', 'modified_by', 'creation', 'owner', '_user_tags', '_comments', '_assign', '_liked_by')}
    return hashlib.sha256(json.dumps(relevant, sort_keys=True, default=str).encode()).hexdigest()


def after_sales(doc, method=None):
    config = active_policy(doc)
    if not config:
        return
    # Also lock here: direct run_method callers cannot omit the before hook to
    # obtain an unprotected decision. Native owner transactions must still roll back.
    lock_customer(doc.customer)
    facts, decision = evaluate(doc, config)
    exception = None
    if decision['reasons'] and method == 'on_submit':
        from payment_recovery.enforcement.exceptions import approved_exception
        exception = approved_exception(doc, facts['total_credit_exposure'], config)
        if exception:
            decision['outcome'] = 'EXCEPTION'
    values = dict(company=doc.company, customer=doc.customer, sales_doctype=doc.doctype,
        sales_document=doc.name, policy=config.name, mode=decision['mode'], outcome=decision['outcome'],
        reason_codes=','.join(decision['reasons']), currency=facts['currency'],
        exposure=facts['total_credit_exposure'], approved_limit=facts['effective_approved_limit'] or 0,
        has_approved_limit=int(facts['effective_approved_limit'] is not None),
        exception=exception, actor=frappe.session.user, decided_on=now_datetime(),
        policy_hash=policy_hash(config), action=method or 'on_submit')
    if decision['outcome'] == 'BLOCK':
        from payment_recovery.enforcement.audit import rejection_after_rollback
        rejection_after_rollback(values)
        # The structured log remains available if the independent audit connection
        # is unavailable. No customer/contact/financial facts enter this log.
        frappe.logger('recovery_sales', allow_site=True).warning(json.dumps(dict(
            event='SALES_BLOCKED', doctype=doc.doctype, document=doc.name,
            policy=config.name, reasons=decision['reasons'], actor=frappe.session.user)))
        frappe.throw(_('Recovery sales policy blocked this action ({0}). Ask a recovery manager for a document exception.').format(
            ', '.join(decision['reasons'])))
    insert_evidence(access.EVENT, values)
    if decision['outcome'] == 'WARN':
        frappe.msgprint(_('Recovery sales policy warning: {0}').format(', '.join(decision['reasons'])),
                        indicator='orange', title=_('Recovery Sales Policy'))
