"""Scoped operational reports over current lifecycle state, never historical cash.

Columns deliberately exclude message bodies, contact destinations, consent,
provider metadata, reasons and internal payloads. Each native source retains its
own permissions in addition to the current recovery portfolio boundary.
"""
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta

from payment_recovery.configuration.scope import authorized_company
import frappe
from frappe import _
from frappe.utils import today, now_datetime, get_datetime, getdate

from payment_recovery.analytics import collections, metrics, policy
from payment_recovery.forecasting import engine
from payment_recovery.recovery import get_settings
from payment_recovery.security.read_scope import customer_read_scope, scoped_read

SOURCES = {
    'credit_positions': dict(doctype='Customer Recovery Account', date=None, status='status',
        fields=[], amounts=[]),
    'advances': dict(doctype='Recovery Payment Instruction', date=None,
        status='instruction_status', fields=['recovery_account', 'payment_entry', 'recurring_agreement',
            'confirmed_amount', 'instruction_status', 'purpose_code', 'confirmed_on', 'revoked_on'],
        amounts=['confirmed_amount', 'available_amount']),
    'agreements': dict(doctype='Recurring Payment Agreement', date='start_date',
        status='agreement_status', fields=['recovery_account', 'start_date', 'end_date',
            'agreement_status', 'purpose_code', 'currency', 'expected_total',
            'scheduled_installments', 'generated_installments'],
        amounts=['expected_total', 'generated_principal', 'generated_unpaid', 'received_amount',
                 'cancelled_unpaid', 'not_generated_amount']),
    'allocations': dict(doctype='Recovery Payment Allocation', date='posting_date',
        status='allocation_status', fields=['posting_date', 'commitment', 'payment_entry',
            'allocated_amount', 'allocation_status', 'allocation_source', 'purpose_code',
            'allocated_on', 'reversed_on'], amounts=['allocated_amount']),
    'credit_holds': dict(doctype='Credit Hold Request', date='requested_on', status='request_status',
        fields=['requested_on', 'request_status', 'requested_action', 'previous_hold_status',
            'review_date', 'decided_on', 'requested_by', 'decided_by', 'currency'], amounts=[]),
    'temporary_credit': dict(doctype='Temporary Credit Request', date='requested_on', status='request_status',
        fields=['requested_on', 'request_status', 'valid_from', 'valid_until', 'additional_limit',
            'effective_limit', 'decided_on', 'requested_by', 'decided_by', 'currency'], amounts=[]),
    'credit_approvals': dict(doctype='Credit Limit Request', date='requested_on', status='request_status',
        fields=['requested_on', 'request_status', 'requested_limit', 'requested_credit_days',
            'decided_on', 'requested_by', 'decided_by', 'currency'], amounts=[]),
    'commitments': dict(doctype='Customer Payment Commitment', date='promised_date',
        status='commitment_status', fields=['recovery_account', 'promised_date', 'promised_amount',
            'received_amount', 'remaining_amount', 'commitment_status', 'purpose_code',
            'commitment_currency', 'recurring_agreement', 'installment_number'],
        amounts=['promised_amount', 'received_amount', 'remaining_amount']),
    'communications': dict(doctype='Recovery Communication Message', date='created_on',
        status='status', fields=['recovery_account', 'created_on', 'status', 'channel',
            'event_type', 'sent_on', 'delivered_on', 'acknowledged_on', 'attempts'], amounts=[]),
    'escalations': dict(doctype='Recovery Escalation', date='opened_on', status='status',
        fields=['recovery_account', 'opened_on', 'status', 'event_type', 'assigned_to',
            'due_on', 'acknowledged_on', 'resolved_on'], amounts=[]),
    'credit_risk': dict(doctype='Credit Risk Register', date=None, status='risk_status',
        fields=['risk_status', 'risk_code', 'severity', 'currency', 'credit_exposure',
            'effective_approved_limit', 'has_approved_limit', 'risk_amount',
            'risk_amount_available', 'first_detected_on', 'last_detected_on', 'resolved_on'], amounts=[]),
    'financial_reviews': dict(doctype='Recovery Financial Review', date='creation',
        status='review_status', fields=['recovery_account', 'review_status', 'operation',
            'first_seen', 'last_seen', 'acknowledged_on', 'occurrences'], amounts=[]),
}


def source_rows(settings, accounts, filters, spec):
    if not accounts:
        # Native read is still required for an empty dataset.
        if not frappe.has_permission(spec['doctype'], 'read', ignore_share_permissions=True):
            collections.deny()
        return []
    query = {'company': settings.company, 'customer': ['in', sorted(row.customer for row in accounts)]}
    if filters.dataset == 'advances':
        query['recurring_agreement'] = ['is', 'set']
    if spec['date']:
        if spec['date'] in ('promised_date', 'posting_date', 'start_date'):
            query[spec['date']] = ['between', [filters.from_date, filters.to_date]]
        else:
            # Half-open timestamp interval includes all fractions of the final day.
            start = datetime.combine(filters.from_date, time.min)
            end = datetime.combine(filters.to_date + timedelta(days=1), time.min)
            query = [[key, '=', value] if not isinstance(value, list) else [key, *value]
                     for key, value in query.items()]
            query += [[spec['date'], '>=', start], [spec['date'], '<', end]]
    if filters.status:
        if isinstance(query, dict):
            query[spec['status']] = filters.status
        else:
            query.append([spec['status'], '=', filters.status])
    fields = list(dict.fromkeys(['name', 'company', 'customer'] + spec['fields']))
    rows = collections.bounded(spec['doctype'], query, fields)
    account_map = {row.customer: row for row in accounts}
    result = []
    for row in rows:
        account = account_map.get(row.customer)
        if not account or row.company != settings.company:
            collections.deny()
        if 'recovery_account' in spec['fields'] and row.recovery_account != account.name:
            collections.deny()
        if filters.officer and account.assigned_user != filters.officer:
            continue
        if filters.purpose_code and row.purpose_code != filters.purpose_code:
            continue
        result.append(row)
    return result


def agreement_metrics(rows, currency):
    from payment_recovery.commitments import generation
    if not rows:
        if not frappe.has_permission('Customer Payment Commitment', 'read', ignore_share_permissions=True):
            collections.deny()
        return {}
    children = collections.bounded('Customer Payment Commitment',
        {'recurring_agreement': ['in', [row.name for row in rows]]},
        ['name', 'recurring_agreement', 'installment_number', 'installment_key', 'company',
         'customer', 'recovery_account', 'commitment_currency', 'commitment_type', 'purpose_code',
         'purpose_invoice', 'scheduled_due_date', 'promised_amount', 'received_amount',
         'remaining_amount', 'commitment_status'])
    grouped = defaultdict(list)
    for child in children:
        grouped[child.recurring_agreement].append(child)
    result = {}
    for row in rows:
        parent = frappe.get_doc('Recurring Payment Agreement', row.name)
        if parent.currency != currency:
            collections.deny()
        reconciliation = generation.reconcile(parent, children=grouped[row.name])
        principal = metrics.positive(reconciliation['generated_principal'])
        unpaid = metrics.positive(reconciliation['generated_unpaid'])
        cancelled = metrics.positive(reconciliation['cancelled_unpaid'])
        result[row.name] = dict(generated_principal=principal, generated_unpaid=unpaid,
            cancelled_unpaid=cancelled, received_amount=principal-unpaid-cancelled,
            not_generated_amount=metrics.positive(parent.expected_total)-principal,
            cancelled_installments=reconciliation['cancelled_count'])
    return result


def advance_metrics(rows, accounts):
    from payment_recovery.commitments import advance
    settings = get_settings()
    by_account = {row.name: row for row in accounts}
    pairs = {(row.recovery_account, row.recurring_agreement) for row in rows}
    if len(pairs) > 100:
        frappe.throw(_('Advance report group limit exceeded. Refine customer filters.'))
    if not frappe.has_permission('Payment Entry', 'read', ignore_share_permissions=True):
        collections.deny()
    # Native source reads precede the trusted allocation validator. No private
    # instruction reasons returned by get_funds leave this adapter.
    allocations = collections.bounded('Recovery Payment Allocation',
        {'payment_entry': ['in', [row.payment_entry for row in rows]]},
        ['name', 'commitment']) if rows else []
    for row in allocations:
        if not frappe.has_permission('Customer Payment Commitment', 'read', doc=row.commitment,
                                     ignore_share_permissions=True):
            collections.deny()
    for row in rows:
        if not frappe.has_permission('Payment Entry', 'read', doc=row.payment_entry, ignore_share_permissions=True):
            collections.deny()
    result = {}
    for account_name, agreement_name in sorted(pairs):
        parent = frappe.get_doc('Recurring Payment Agreement', agreement_name)
        if not frappe.has_permission(parent.doctype, 'read', doc=parent, ignore_share_permissions=True):
            collections.deny()
        account = by_account[account_name]
        if parent.company != account.company or parent.customer != account.customer or parent.recovery_account != account.name:
            collections.deny()
        for fund in advance.get_funds(account, parent, settings):
            result[fund['instruction']] = metrics.positive(fund['remaining'])
    return result, advance.enabled(settings)


def normalize(rows, accounts, filters, spec, currency):
    account_map = {row.customer: row for row in accounts}
    records = []
    current = now_datetime()
    recurring = agreement_metrics(rows, currency) if filters.dataset == 'agreements' else {}
    available, advance_enabled = advance_metrics(rows, accounts) if filters.dataset == 'advances' else ({}, False)
    for row in rows:
        source_currency = row.get('commitment_currency') or row.get('currency')
        if source_currency and source_currency != currency:
            frappe.throw(_('Unlike or unknown currencies cannot be added.'))
        record = dict(row)
        record.update(reference=record.pop('name'), source_doctype=spec['doctype'],
            officer=account_map[row.customer].assigned_user or 'Unassigned',
            status=row[spec['status']], currency=currency)
        record.update(recurring.get(row.name, {}))
        if filters.dataset == 'advances':
            record.update(available_amount=available.get(row.name, metrics.ZERO),
                availability_basis='Current validated unused capacity' if advance_enabled else 'Advance allocation disabled; available amount is zero')
        for field in spec['amounts']:
            record[field] = metrics.positive(record.get(field))
        if filters.dataset == 'commitments':
            if record['promised_amount'] != record['received_amount'] + record['remaining_amount']:
                frappe.throw(_('Commitment balance requires review.'))
            record['due_state'] = ('Overdue' if getdate(row.promised_date) < filters.as_of else
                                   'Due Today' if getdate(row.promised_date) == filters.as_of else 'Upcoming')
            record['fulfillment_percent'] = metrics.percent(record['received_amount'], record['promised_amount'])
        elif filters.dataset == 'allocations':
            # Stored applications/reversals are not independent receipts. Both
            # linked native source reads remain mandatory for drill-down IDs.
            for doctype, name in (('Payment Entry', row.payment_entry),
                                  ('Customer Payment Commitment', row.commitment)):
                doc = frappe.get_doc(doctype, name)
                if not frappe.has_permission(doctype, 'read', doc=doc, ignore_share_permissions=True):
                    collections.deny()
                customer = doc.party if doctype == 'Payment Entry' else doc.customer
                if doc.company != row.company or customer != row.customer:
                    collections.deny()
        elif filters.dataset == 'temporary_credit':
            for field in ('additional_limit', 'effective_limit'):
                record[field] = metrics.positive(row[field])
            record['validity_at_as_of'] = ('Not Approved' if row.request_status != 'Approved' else
                'Not Yet Valid' if getdate(row.valid_from) > filters.as_of else
                'Expired' if getdate(row.valid_until) < filters.as_of else 'Within Approved Window')
        elif filters.dataset == 'credit_approvals':
            record['requested_limit'] = metrics.positive(row.requested_limit)
        elif filters.dataset == 'escalations':
            due = get_datetime(row.due_on) if row.due_on else None
            resolved = get_datetime(row.resolved_on) if row.resolved_on else None
            opened = get_datetime(row.opened_on)
            if resolved and resolved < opened:
                frappe.throw(_('Escalation timestamps require review.'))
            record['sla_breached'] = bool(due and (resolved or current) > due)
            record['resolution_hours'] = round((resolved - opened).total_seconds() / 3600, 2) if resolved else None
        elif filters.dataset == 'credit_risk':
            from payment_recovery.credit.aging_reporting import is_fresh_record
            record['recent_detection'] = is_fresh_record(row, current)
            for field in ('credit_exposure', 'effective_approved_limit', 'risk_amount'):
                record[field] = metrics.money(row.get(field))
            record['utilization_percent'] = (metrics.percent(max(metrics.ZERO, record['credit_exposure']),
                record['effective_approved_limit']) if row.has_approved_limit else None)
        records.append(record)
    return records


def summarize(records, filters, spec):
    if filters.dataset == 'credit_positions':
        from payment_recovery.analytics import credit
        return credit.summarize(records)
    result = dict(record_count=len(records), status_counts=dict(Counter(row['status'] for row in records)))
    for field in spec['amounts']:
        result[field] = sum((row[field] for row in records), metrics.ZERO)
    if filters.dataset == 'commitments':
        eligible = [r for r in records if r['status'] not in ('Cancelled', 'Superseded')]
        broken = sum(r['status'] in ('Broken Promise', 'Partially Paid - Overdue') for r in eligible)
        result.update(eligible_promises=len(eligible), broken_promises=broken,
            broken_promise_percent=metrics.percent(broken, len(eligible)),
            fulfillment_percent=metrics.percent(sum((r['received_amount'] for r in eligible), metrics.ZERO),
                sum((r['promised_amount'] for r in eligible), metrics.ZERO)))
    elif filters.dataset == 'allocations':
        result['active_applied_amount'] = sum((r['allocated_amount'] for r in records if r['status'] == 'Active'), metrics.ZERO)
        result['reversed_amount'] = sum((r['allocated_amount'] for r in records if r['status'] == 'Reversed'), metrics.ZERO)
        result['application_basis'] = 'Applications and reversals are management history, never additional cash receipts.'
    elif filters.dataset == 'temporary_credit':
        result['validity_counts'] = dict(Counter(r['validity_at_as_of'] for r in records))
    elif filters.dataset == 'communications':
        acknowledged = sum(bool(r['acknowledged_on']) for r in records)
        result.update(acknowledged_messages=acknowledged,
            acknowledgment_percent=metrics.percent(acknowledged, len(records)),
            effectiveness_basis='Recorded acknowledgment only; no causal attribution to cash collections.')
    elif filters.dataset == 'escalations':
        resolved = [r['resolution_hours'] for r in records if r['resolution_hours'] is not None]
        result.update(sla_breaches=sum(r['sla_breached'] for r in records),
            resolved_count=len(resolved), average_resolution_hours=round(sum(resolved)/len(resolved), 2) if resolved else None,
            sla_basis='Current state at execution; resolved cases use actual resolution time, open cases use execution time.')
    elif filters.dataset == 'credit_risk':
        result.update(affected_customers=len({r['customer'] for r in records}),
            stale_detections=sum(not r['recent_detection'] for r in records),
            exposure_basis='Exposure and overlapping risk amounts are per condition and must not be added across conditions.')
    return result


@scoped_read
def run(dataset, values=None):
    if not isinstance(dataset, str) or dataset not in SOURCES:
        frappe.throw(_('Unsupported operational report.'))
    try:
        filters = policy.parse_filters(dataset, {} if values is None else values, today=today())
    except ValueError as error:
        frappe.throw(_(str(error)))
    with authorized_company(filters.company), customer_read_scope(filters.customer):
        settings = get_settings()
        currency = engine.check_access(settings)
        if filters.company and filters.company != settings.company:
            collections.deny()
        accounts = collections.account_scope(settings, filters)
        spec = SOURCES[dataset]
        if dataset == 'credit_positions':
            from payment_recovery.analytics import credit
            records = credit.records(settings, accounts, filters, currency)
        else:
            records = normalize(source_rows(settings, accounts, filters, spec), accounts, filters, spec, currency)
        summary = summarize(records, filters, spec)
        if filters.group_by:
            key = {'day': spec['date'], 'event': 'event_type', 'purpose': 'purpose_code'}.get(filters.group_by, filters.group_by)
            groups = defaultdict(list)
            for row in records:
                value = str(row.get(key) or 'Unspecified')
                groups[value[:10] if filters.group_by == 'day' else value].append(row)
            records = [dict(dimension=key, **summarize(group, filters, spec), currency=currency)
                       for key, group in sorted(groups.items())]
        else:
            records.sort(key=lambda row: row['reference'])
        return dict(dataset=dataset, company=settings.company, currency=currency,
            as_of=str(filters.as_of), from_date=str(filters.from_date), to_date=str(filters.to_date),
            time_basis=filters.time_basis, officer_basis='Current authorized portfolio officer; no historical officer inference.',
            summary=summary, total_rows=len(records), group_by=filters.group_by,
            page=filters.page, page_size=filters.page_size,
            records=records[filters.offset:filters.offset + filters.page_size], accounting_writes=0)


@frappe.whitelist(methods=['GET'])
def get_operations(dataset, filters=None):
    if isinstance(filters, str):
        filters = frappe.parse_json(filters)
    return run(dataset, filters)
