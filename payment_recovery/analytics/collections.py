"""Bounded, read-only cash collection facts within current recovery scope.

No cache or prepared results: permissions and assignment evidence are rechecked
on every execution. Purpose confirmations partition receipts; allocations never
increase cash. Source overflow fails closed instead of returning partial totals.
"""
from collections import defaultdict

from payment_recovery.configuration.scope import authorized_company
import frappe
from frappe import _
from frappe.utils import today

from payment_recovery.analytics import metrics, policy
from payment_recovery.forecasting import attribution, engine
from payment_recovery.recovery import get_settings
from payment_recovery.security.read_scope import scoped_read
from payment_recovery.security.policies import can_access_account

MAX_ACCOUNTS = 1000
MAX_FACTS = 10000
PAYMENT = 'Payment Entry'
INSTRUCTION = 'Recovery Payment Instruction'


def deny():
    frappe.throw(_('Collection report access denied.'), frappe.PermissionError)


def bounded(doctype, filters, fields, *, maximum=MAX_FACTS, trusted=False):
    """Trusted history reads carry only already-authorized account identities."""
    if not trusted and not frappe.has_permission(doctype, 'read', ignore_share_permissions=True):
        deny()
    rows = (frappe.get_all if trusted else frappe.get_list)(
        doctype, filters=filters, fields=fields, order_by='name asc',
        limit_page_length=maximum + 1,
    )
    if len(rows) > maximum:
        frappe.throw(_('Report source limit exceeded. Refine the company, customer or date filters.'))
    if not trusted:
        for row in rows:
            if not frappe.has_permission(doctype, 'read', doc=row.name, ignore_share_permissions=True):
                deny()
    return rows


def account_scope(settings, filters):
    query = {'company': settings.company}
    if filters.customer:
        query['customer'] = filters.customer
    if filters.priority:
        query['priority'] = filters.priority
    rows = bounded(engine.ACCOUNT, query,
        ['name', 'company', 'customer', 'assigned_user', 'priority', 'recovery_status',
         'next_followup_date'], maximum=MAX_ACCOUNTS)
    rows = [row for row in rows if can_access_account(row)]
    # A guessed customer must not reveal even whether it has receipts.
    if filters.customer and not rows:
        deny()
    customers = [row.customer for row in rows]
    if len(customers) != len(set(customers)):
        frappe.throw(_('Duplicate recovery accounts require review.'))
    return rows


def historical_receipts(settings, accounts, filters, currency):
    if not accounts:
        return []
    rows = bounded(PAYMENT, {
        'company': settings.company, 'party_type': 'Customer',
        'party': ['in', sorted(row.customer for row in accounts)],
        'payment_type': 'Receive', 'docstatus': 1, 'is_opening': 'No',
        'paid_from': settings.receivable_account,
        'posting_date': ['between', [filters.from_date, filters.to_date]],
    }, ['name', 'company', 'party', 'posting_date', 'base_received_amount',
        'mode_of_payment', 'docstatus', 'is_opening', 'payment_type', 'party_type'])
    history = defaultdict(list)
    account_map = {row.name: row for row in accounts}
    for log in bounded('Recovery Assignment Log', {
        'company': settings.company, 'recovery_account': ['in', sorted(account_map)],
    }, ['name', 'recovery_account', 'customer', 'previous_officer', 'new_officer', 'assigned_on'], trusted=True):
        if log.customer != account_map[log.recovery_account].customer:
            frappe.throw(_('Assignment history customer mismatch.'))
        history[log.recovery_account].append(log)
    for logs in history.values():
        logs.sort(key=lambda row: (str(row.assigned_on or ''), row.name))
    by_customer = {row.customer: row for row in accounts}
    receipts = []
    for row in rows:
        officer = attribution.resolve_officer(by_customer[row.party], row.posting_date, history)
        if filters.officer and officer != filters.officer:
            continue
        if filters.payment_mode and row.mode_of_payment != filters.payment_mode:
            continue
        receipts.append(dict(reference=row.name, company=row.company, customer=row.party,
            date=str(row.posting_date), amount=row.base_received_amount, currency=currency,
            historical_officer=officer, payment_mode=row.mode_of_payment,
            docstatus=row.docstatus, is_opening=row.is_opening,
            payment_type=row.payment_type, party_type=row.party_type))
    return metrics.eligible_receipts(receipts, company_currency=currency)


def purpose_rows(settings, accounts, receipts, currency):
    if not receipts:
        return []
    account_map = {row.customer: row.name for row in accounts}
    receipt_map = {row['reference']: row for row in receipts}
    instructions = bounded(INSTRUCTION, {
        'company': settings.company, 'payment_entry': ['in', sorted(receipt_map)],
    }, ['name', 'payment_entry', 'company', 'customer', 'recovery_account',
        'purpose_code', 'confirmed_amount', 'instruction_status'])
    normalized = []
    for row in instructions:
        receipt = receipt_map[row.payment_entry]
        if row.customer != receipt['customer'] or row.recovery_account != account_map[receipt['customer']]:
            deny()
        normalized.append(dict(row, status=row.instruction_status, currency=currency))
    # Validate the complete partition before exposing a filtered subset.
    metrics.receipt_purposes(receipts, normalized, company_currency=currency)
    active = {row['payment_entry']: row for row in normalized if row['status'] == 'Active'}
    result = []
    for receipt in receipts:
        instruction = active.get(receipt['reference'])
        confirmed = metrics.money(instruction['confirmed_amount']) if instruction else metrics.ZERO
        if confirmed:
            result.append({**receipt, 'amount': confirmed, 'purpose': instruction['purpose_code']})
        residual = receipt['amount'] - confirmed
        if residual:
            result.append({**receipt, 'amount': residual, 'purpose': metrics.UNCONFIRMED_PURPOSE})
    return result


@scoped_read
def run(values=None):
    try:
        filters = policy.parse_filters('collections', {} if values is None else values, today=today())
    except ValueError as error:
        frappe.throw(_(str(error)))
    with authorized_company(filters.company):
        settings = get_settings()
        currency = engine.check_access(settings)
        if filters.company and filters.company != settings.company:
            deny()
        accounts = account_scope(settings, filters)
        receipts = historical_receipts(settings, accounts, filters, currency)
        use_purpose = filters.group_by == 'purpose' or filters.purpose_code
        facts = purpose_rows(settings, accounts, receipts, currency) if use_purpose else receipts
        if filters.purpose_code:
            facts = [row for row in facts if row['purpose'] == filters.purpose_code]
        group = filters.group_by
        dimensions = {'officer': 'historical_officer', 'day': 'date', 'payment_mode': 'payment_mode'}
        if group:
            totals = defaultdict(lambda: metrics.ZERO)
            identities = defaultdict(set)
            for row in facts:
                key = row.get(dimensions.get(group, group)) or 'Unspecified'
                totals[key] += row['amount']
                identities[key].add(row['reference'])
            records = [dict(dimension=key, amount=totals[key], receipt_count=len(identities[key]), currency=currency)
                       for key in sorted(totals)]
        else:
            records = sorted(facts, key=lambda row: (row['date'], row['reference'], row.get('purpose', '')))
        amount = sum((row['amount'] for row in facts), metrics.ZERO)
        return dict(company=settings.company, currency=currency, as_of=str(filters.as_of),
            from_date=str(filters.from_date), to_date=str(filters.to_date),
            time_basis=filters.time_basis, group_by=group,
            definition='Submitted non-opening Customer Receive Payment Entries on the configured receivable account; base_received_amount. Current authorized portfolio. Purpose confirmations partition cash; applications are not extra receipts.',
            total_amount=amount, receipt_count=len({row['reference'] for row in facts}),
            total_rows=len(records), page=filters.page, page_size=filters.page_size,
            records=records[filters.offset:filters.offset + filters.page_size], accounting_writes=0)


@frappe.whitelist(methods=['GET'])
def get_collections(filters=None):
    if isinstance(filters, str):
        filters = frappe.parse_json(filters)
    return run(filters)
