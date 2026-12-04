"""Native historical forecast observations and scoped target comparisons."""
import frappe
from frappe import _
from payment_recovery.analytics import forecast


def execute(filters=None):
    if not frappe.has_permission('Customer Recovery Account', 'report', ignore_share_permissions=True):
        forecast.collections.deny()
    values = dict(filters or {})
    dataset = values.pop('dataset', 'targets')
    result = forecast.run(dataset, values)
    columns = []
    def column(field, label, kind='Data', options=None, width=150):
        columns.append(dict(fieldname=field, label=_(label), fieldtype=kind, options=options, width=width))
    if result['group_by']:
        column('dimension', 'Group', width=210)
        column('observations', 'Observations', 'Int')
        if dataset == 'forecast_accuracy':
            column('completed_observations', 'Completed Observations', 'Int')
            column('mean_absolute_error', 'Mean Absolute Error', 'Currency', 'currency')
            column('mean_forecast_error', 'Mean Forecast Error', 'Currency', 'currency')
    else:
        column('source_doctype', 'Source Type')
        column('reference', 'Record', 'Dynamic Link', 'source_doctype', 190)
        column('status', 'Status')
        column('from_date', 'Period Starts', 'Date')
        column('to_date', 'Period Ends', 'Date')
        if dataset == 'targets':
            column('scope', 'Target Scope')
            column('customer', 'Customer', 'Link', 'Customer', 200)
            column('officer', 'Historical Receipt Officer', width=200)
            for field in ('period_target', 'target_to_date', 'actual_receipts', 'shortfall_to_date', 'target_remaining'):
                column(field, field.replace('_', ' ').title(), 'Currency', 'currency')
            column('achievement_percent', 'Achievement of Target to Date %', 'Percent')
        else:
            column('forecast_date', 'Snapshot Date', 'Date')
            column('horizon', 'Horizon Days', 'Int')
            for field in ('projected', 'balance_capped_projection', 'actual', 'forecast_error', 'absolute_error', 'capped_forecast_error'):
                column(field, field.replace('_', ' ').title(), 'Currency', 'currency')
            column('review_customers', 'Snapshot Customers Requiring Review', 'Int')
            column('excess_promises', 'Snapshot Excess Promises', 'Currency', 'currency')
            column('realization_percent', 'Realization to Date %', 'Percent')
    column('currency', 'Currency', 'Link', 'Currency')
    summary = [dict(label=_('Filtered Observations'), value=result['summary']['observations'], datatype='Int')]
    return columns, result['records'], _(result['time_basis'])+' '+_(result['summary']['basis']), None, summary, 1
