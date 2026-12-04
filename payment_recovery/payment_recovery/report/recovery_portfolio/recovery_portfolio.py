"""Native scoped portfolio, aging and operational workload."""
import frappe
from frappe import _
from payment_recovery.analytics import portfolio


def execute(filters=None):
    if not frappe.has_permission('Customer Recovery Account', 'report', ignore_share_permissions=True):
        portfolio.collections.deny()
    result = portfolio.run(dict(filters or {}))
    columns = []
    def column(field, label, kind='Data', options=None, width=145):
        columns.append(dict(fieldname=field, label=_(label), fieldtype=kind, options=options, width=width))
    if result['group_by']:
        column('dimension', 'Group', width=210)
    else:
        column('reference', 'Recovery Account', 'Link', 'Customer Recovery Account', 190)
        column('customer', 'Customer', 'Link', 'Customer', 190)
        column('officer', 'Current Officer', width=200)
        column('priority', 'Current Priority')
        column('status', 'Current Status')
        column('next_followup_date', 'Next Follow-up Date', 'Date')
    labels = {'range0':'Positive Before Aging Date', 'range1':'Positive 0-30 Days',
        'range2':'Positive 31-60 Days', 'range3':'Positive 61-90 Days',
        'range4':'Positive 91-120 Days', 'range5':'Positive 121+ Days'}
    for field in portfolio.MONEY_FIELDS:
        column(field, labels.get(field, field.replace('_', ' ').title()), 'Currency', 'currency')
    for field in portfolio.COUNT_FIELDS:
        column(field, field.replace('_', ' ').title(), 'Int')
    column('currency', 'Currency', 'Link', 'Currency')
    summary = [dict(label=_(field.replace('_', ' ').title()), value=result['summary'][field],
        datatype='Currency' if field in portfolio.MONEY_FIELDS else 'Int', currency=result['currency'])
        for field in ('net_outstanding', 'gross_receivable', 'unallocated_credit', 'overdue_followups')]
    return columns, result['records'], _(result['time_basis']), None, summary, 1
