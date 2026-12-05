"""Authorized company comparisons with separate currency totals and no FX policy."""
from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import today

from payment_recovery.analytics import collections, metrics, operations, policy, portfolio
from payment_recovery.configuration.registry import read_settings
from payment_recovery.configuration.scope import authorize_company, authorized_company, permitted_companies
from payment_recovery.security.policies import require

DATASETS = {
    'collections': (('qualifying_cash',), ('receipt_count',)),
    'portfolio': (portfolio.MONEY_FIELDS, portfolio.COUNT_FIELDS),
    'commitments': (('promised_amount', 'received_amount', 'remaining_amount'),
                    ('record_count', 'eligible_promises', 'broken_promises')),
}
FILTERS = {'from_date', 'to_date', 'as_of', 'customer', 'officer', 'priority', 'status'}


def run(values=None):
    require('view_company_customers')
    if not frappe.has_permission('Customer Recovery Account', 'report', ignore_share_permissions=True):
        collections.deny()
    if not isinstance(values if values is not None else {}, dict):
        frappe.throw(_('Invalid consolidated filters.'))
    values = dict(values or {})
    if set(values) - FILTERS - {'dataset', 'companies'}:
        frappe.throw(_('Unsupported consolidated filter.'))
    dataset = values.pop('dataset', 'collections')
    if not isinstance(dataset, str) or dataset not in DATASETS:
        frappe.throw(_('Unsupported consolidated dataset.'))
    requested = values.pop('companies', None)
    try:
        policy.parse_filters(dataset, values, today=today())
    except ValueError as error:
        frappe.throw(_(str(error)))
    if requested == []:
        requested = None  # Native MultiSelectList's unfiltered state.
    if requested is not None and (not isinstance(requested, list) or not requested
            or any(not isinstance(c, str) or not c for c in requested)
            or len(requested) != len(set(requested))):
        frappe.throw(_('Select distinct recovery companies.'))
    companies = requested if requested is not None else permitted_companies(capability='view_company_customers')
    if len(companies) > 20:
        frappe.throw(_('Select at most 20 companies per consolidated report.'))
    # Authorize the entire selection before reading any company's facts. A denied
    # explicit identity never turns into a partial report or default selection.
    companies = sorted(authorize_company(company, capability='view_company_customers') for company in companies)
    money_fields, count_fields = DATASETS[dataset]
    totals = defaultdict(lambda: {**{f: metrics.ZERO for f in money_fields},
                                 **{f: 0 for f in count_fields}})
    records = []
    for company in companies:
        with authorized_company(company, capability='view_company_customers'):
            settings = read_settings()
            currency = frappe.db.get_value('Company', company, 'default_currency')
            row = dict(company=company, currency=currency, status='DISABLED')
            if not settings.enabled:
                records.append(row)
                continue
            filters = dict(values, company=company, page=1, page_size=1)
            if dataset == 'collections':
                result = collections.run(filters)
                summary = dict(qualifying_cash=result['total_amount'], receipt_count=result['receipt_count'])
            elif dataset == 'portfolio':
                result = portfolio.run(filters)
                summary = result['summary']
            else:
                result = operations.run('commitments', filters)
                summary = result['summary']
            if result['company'] != company or result['currency'] != currency:
                collections.deny()
            row['status'] = 'READY'
            for field in money_fields:
                row[field] = metrics.money(summary[field])
                totals[currency][field] += row[field]
            for field in count_fields:
                row[field] = int(summary[field])
                totals[currency][field] += row[field]
            records.append(row)
    return dict(dataset=dataset, records=records,
        currency_totals=[dict(currency=currency, **total) for currency, total in sorted(totals.items())],
        accounting_writes=0,
        definition='Current authorized portfolio. Disabled companies have no financial totals. Currency totals are separate; no currency conversion or mixed-currency grand total. Promise amounts are not cash receipts.')


@frappe.whitelist(methods=['GET'])
def get_consolidated(filters=None):
    return run(frappe.parse_json(filters) if isinstance(filters, str) else filters)
