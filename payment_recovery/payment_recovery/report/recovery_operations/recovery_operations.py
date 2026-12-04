"""Native operational metrics; current states and source-native read boundaries."""
import frappe
from frappe import _
from payment_recovery.analytics import operations


def execute(filters=None):
    if not frappe.has_permission('Customer Recovery Account', 'report', ignore_share_permissions=True):
        operations.collections.deny()
    values = dict(filters or {})
    dataset = values.pop('dataset', 'commitments')
    result = operations.run(dataset, values)
    columns = []
    def column(field, label, kind='Data', options=None, width=140):
        columns.append(dict(fieldname=field, label=_(label), fieldtype=kind, options=options, width=width))
    if result['group_by']:
        column('dimension', 'Group', width=210)
        column('record_count', 'Records', 'Int')
    else:
        column('source_doctype', 'Source Type', 'Data')
        column('reference', 'Record', 'Dynamic Link', 'source_doctype', 170)
        column('customer', 'Customer', 'Link', 'Customer', 190)
        column('officer', 'Current Portfolio Officer', width=210)
        column('status', 'Current Status')
    for field in operations.SOURCES[dataset]['amounts']:
        column(field, field.replace('_', ' ').title(), 'Currency', 'currency')
    if dataset == 'commitments' and not result['group_by']:
        column('promised_date', 'Promise Due Date', 'Date')
        column('due_state', 'Due State at As Of')
        column('fulfillment_percent', 'Current Fulfillment %', 'Percent')
        column('recurring_agreement', 'Recurring Agreement', 'Link', 'Recurring Payment Agreement')
    if dataset == 'agreements' and not result['group_by']:
        column('start_date', 'Agreement Starts', 'Date')
        column('end_date', 'Agreement Ends', 'Date')
        column('scheduled_installments', 'Scheduled Installments', 'Int')
        column('generated_installments', 'Generated Installments', 'Int')
        column('cancelled_installments', 'Cancelled Installments', 'Int')
    if dataset == 'advances' and not result['group_by']:
        column('payment_entry', 'Receipt', 'Link', 'Payment Entry')
        column('recurring_agreement', 'Recurring Agreement', 'Link', 'Recurring Payment Agreement')
        column('availability_basis', 'Availability Basis', width=260)
    if dataset == 'allocations':
        if result['group_by']:
            column('active_applied_amount', 'Active Applied Amount', 'Currency', 'currency')
            column('reversed_amount', 'Reversed Amount', 'Currency', 'currency')
        else:
            column('posting_date', 'Receipt Posting Date', 'Date')
            column('payment_entry', 'Receipt', 'Link', 'Payment Entry')
            column('commitment', 'Promise', 'Link', 'Customer Payment Commitment')
            column('reversed_on', 'Reversed On', 'Datetime')
    if dataset in ('credit_holds', 'temporary_credit', 'credit_approvals') and not result['group_by']:
        column('requested_on', 'Requested On', 'Datetime')
        column('decided_on', 'Decided On', 'Datetime')
        if dataset == 'credit_holds':
            column('requested_action', 'Requested Action')
            column('review_date', 'Review Date', 'Date')
        elif dataset == 'temporary_credit':
            column('additional_limit', 'Additional Limit Requested', 'Currency', 'currency')
            column('effective_limit', 'Recorded Effective Limit', 'Currency', 'currency')
            column('valid_from', 'Valid From', 'Date')
            column('valid_until', 'Valid Until', 'Date')
            column('validity_at_as_of', 'Validity at As Of', width=200)
        else:
            column('requested_limit', 'Requested Limit', 'Currency', 'currency')
            column('requested_credit_days', 'Requested Credit Days', 'Int')
    if dataset == 'credit_positions':
        from payment_recovery.analytics.credit import MONEY_FIELDS
        for field in MONEY_FIELDS:
            column(field, field.replace('_', ' ').title(), 'Currency', 'currency')
        if result['group_by']:
            column('held_customers', 'Held Customers', 'Int')
            column('unconfigured_limits', 'Unconfigured Limits', 'Int')
        if not result['group_by']:
            column('utilization_percent', 'Approved Utilization %', 'Percent')
            column('credit_hold', 'Credit Hold', 'Check')
            column('hold_review_date', 'Hold Review Date', 'Date')
            column('hold_review_due', 'Hold Review Due', 'Check')
            column('temporary_expiry', 'Active Temporary Expiry', 'Date')
    if dataset == 'credit_risk' and not result['group_by']:
        for field, label, kind in [('severity','Severity','Data'),('risk_code','Risk Code','Data'),
            ('credit_exposure','Assessed Exposure','Currency'),('effective_approved_limit','Assessed Limit','Currency'),
            ('utilization_percent','Assessed Utilization %','Percent'),('recent_detection','Recent Detection','Check')]:
            column(field,label,kind,'currency' if kind=='Currency' else None)
    if dataset == 'escalations':
        column('sla_breaches' if result['group_by'] else 'sla_breached', 'SLA Breaches', 'Int')
        column('average_resolution_hours' if result['group_by'] else 'resolution_hours', 'Resolution Hours', 'Float')
    if dataset == 'communications' and not result['group_by']:
        column('channel','Channel')
        column('event_type','Event')
        column('created_on','Created On','Datetime')
        column('acknowledged_on','Acknowledged On','Datetime')
    column('currency','Currency','Link','Currency')
    summary = [dict(label=_('Filtered Records'), value=result['summary']['record_count'], datatype='Int'),
               dict(label=_('Filtered Rows'), value=result['total_rows'], datatype='Int')]
    message = _(result['time_basis']) + ' ' + _('Officer means current portfolio assignment. Operational amounts are not cash receipts. Filters and pagination apply to current authorized scope.')
    return columns, result['records'], message, None, summary, 1
