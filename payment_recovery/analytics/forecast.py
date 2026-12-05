"""Target observations and immutable snapshot trends; overlapping rows are not cash totals."""
from collections import defaultdict
from dataclasses import replace

from payment_recovery.configuration.scope import authorized_company
import frappe
from frappe import _
from frappe.utils import getdate, today

from payment_recovery.analytics import collections, metrics, policy
from payment_recovery.forecasting import engine, snapshots
from payment_recovery.recovery import get_settings
from payment_recovery.security.read_scope import scoped_read


def receipt_facts(settings, accounts, filters, currency, start, end):
    end = min(end, filters.as_of)
    if start > end:
        return []
    return collections.historical_receipts(settings, accounts,
        replace(filters, from_date=start, to_date=end, officer=None), currency)


def target_records(settings, accounts, filters, currency):
    if filters.priority:
        frappe.throw(_('Priority cannot filter overlapping target scopes.'))
    query = dict(company=settings.company, from_date=['<=', filters.to_date], to_date=['>=', filters.from_date])
    if filters.status:
        query['target_status'] = filters.status
    if filters.customer:
        query.update(target_scope='Customer', customer=filters.customer)
    if filters.officer:
        query.update(target_scope='Officer', assigned_user=filters.officer)
    if filters.customer and filters.officer:
        frappe.throw(_('Select either customer targets or officer targets.'))
    rows = collections.bounded('Recovery Target', query, ['name', 'company', 'currency',
        'target_scope', 'customer', 'assigned_user', 'from_date', 'to_date', 'target_amount', 'target_status'])
    receipts = receipt_facts(settings, accounts, filters, currency, filters.from_date, filters.to_date)
    records = []
    for row in rows:
        if row.currency != currency:
            collections.deny()
        start, end = max(getdate(row.from_date), filters.from_date), min(getdate(row.to_date), filters.to_date)
        actual = metrics.ZERO
        for receipt in receipts:
            if not start <= getdate(receipt['date']) <= end:
                continue
            if row.target_scope == 'Customer' and receipt['customer'] != row.customer:
                continue
            if row.target_scope == 'Officer' and receipt['historical_officer'] != row.assigned_user:
                continue
            actual += receipt['amount']
        full_days = (getdate(row.to_date) - getdate(row.from_date)).days + 1
        if full_days < 1 or row.target_scope not in ('Company', 'Customer', 'Officer'):
            frappe.throw(_('Invalid target requires review.'))
        target = metrics.positive(row.target_amount, zero=False)
        period_target = metrics.money(target * ((end-start).days + 1) / full_days)
        elapsed = max(0, (min(end, filters.as_of)-start).days + 1)
        to_date = metrics.money(target * elapsed / full_days)
        records.append(dict(reference=row.name, source_doctype='Recovery Target',
            customer=row.customer, officer=row.assigned_user, scope=row.target_scope, status=row.target_status,
            from_date=str(row.from_date), to_date=str(row.to_date), period_start=str(start), period_end=str(end),
            currency=currency, target_amount=target, period_target=period_target, target_to_date=to_date,
            actual_receipts=actual, shortfall_to_date=max(metrics.ZERO, to_date-actual),
            achievement_percent=metrics.percent(actual, to_date),
            target_remaining=max(metrics.ZERO, period_target-actual)))
    return records


def snapshot_records(settings, accounts, filters, currency):
    if filters.customer or filters.officer or filters.priority:
        frappe.throw(_('Snapshot analytics require the full immutable company scope; customer, officer and priority filters are unsupported.'))
    rows = collections.bounded(snapshots.DT, dict(company=settings.company,
        forecast_date=['between', [filters.from_date, filters.to_date]]),
        ['name', 'company', 'currency', 'forecast_date', 'from_date', 'to_date'], maximum=200)
    receipts = receipt_facts(settings, accounts, filters, currency,
        min((getdate(row.from_date) for row in rows), default=filters.as_of), filters.as_of) if rows else []
    allowed = {row.customer for row in accounts}
    records = []
    for row in rows:
        doc = frappe.get_doc(snapshots.DT, row.name)
        payload = snapshots.verify_snapshot(doc)
        customers = {item['customer'] for item in payload['customer_scope']}
        if not customers.issubset(allowed) or doc.currency != currency:
            collections.deny()
        start, end = getdate(doc.from_date), getdate(doc.to_date)
        horizon = (end-start).days + 1
        if not 1 <= horizon <= 90:
            frappe.throw(_('Unexpected snapshot horizon.'))
        actual = sum((receipt['amount'] for receipt in receipts
            if receipt['customer'] in customers and start <= getdate(receipt['date']) <= end), metrics.ZERO)
        capped = (payload.get('reconciliation') or {}).get('balance_capped_projection')
        result = metrics.forecast_accuracy(doc.projected_amount, capped, actual, end, filters.as_of)
        status = 'Completed' if result['period_completed'] else 'Incomplete'
        if filters.status and filters.status != status:
            continue
        discrepancy = (payload.get('reconciliation') or {}).get('review_required')
        # Store only approved aggregate facts, never the private immutable payload.
        records.append(dict(reference=row.name, source_doctype=snapshots.DT, snapshot=row.name,
            forecast_date=str(row.forecast_date), from_date=str(start), to_date=str(end),
            horizon=horizon, status=status, currency=currency, review_customers=discrepancy,
            excess_promises=(payload.get('reconciliation') or {}).get('total_excess_promises'), **result))
    return records


@scoped_read
def run(dataset, values=None):
    if dataset not in ('targets', 'forecast_accuracy'):
        frappe.throw(_('Unsupported forecast analytics dataset.'))
    try:
        filters = policy.parse_filters(dataset, {} if values is None else values, today=today())
    except ValueError as error:
        frappe.throw(_(str(error)))
    with authorized_company(filters.company):
        settings = get_settings()
        currency = engine.check_access(settings)
        if filters.company and filters.company != settings.company:
            collections.deny()
        accounts = collections.account_scope(settings, filters)
        records = (target_records if dataset == 'targets' else snapshot_records)(settings, accounts, filters, currency)
        summary = dict(observations=len(records), basis='Overlapping target scopes and forecast observations must not be added as cash receipts.')
        if filters.group_by:
            groups = defaultdict(list)
            for row in records:
                groups[str(row.get(filters.group_by) or 'Unspecified')].append(row)
            grouped = []
            for dimension, observations in sorted(groups.items()):
                result = dict(dimension=dimension, observations=len(observations), currency=currency)
                if dataset == 'forecast_accuracy':
                    completed = [r for r in observations if r['period_completed']]
                    result['completed_observations'] = len(completed)
                    result['mean_absolute_error'] = metrics.money(sum((r['absolute_error'] for r in completed), metrics.ZERO) / len(completed)) if completed else None
                    result['mean_forecast_error'] = metrics.money(sum((r['forecast_error'] for r in completed), metrics.ZERO) / len(completed)) if completed else None
                grouped.append(result)
            records = grouped
        else:
            records.sort(key=lambda row: (row.get('forecast_date') or row['from_date'], row['reference']))
        return dict(dataset=dataset, company=settings.company, currency=currency, as_of=str(filters.as_of),
            from_date=str(filters.from_date), to_date=str(filters.to_date), time_basis=filters.time_basis,
            summary=summary, group_by=filters.group_by, total_rows=len(records),
            page=filters.page, page_size=filters.page_size,
            records=records[filters.offset:filters.offset+filters.page_size], accounting_writes=0)


@frappe.whitelist(methods=['GET'])
def get_forecast_analytics(dataset, filters=None):
    if isinstance(filters, str):
        filters = frappe.parse_json(filters)
    return run(dataset, filters)
