"""Native report adapter: export remains governed by native reference permissions."""
import frappe
from frappe import _
from payment_recovery.analytics.collections import run


def execute(filters=None):
    # Recheck even when directly invoked instead of via query_report.run.
    if not frappe.has_permission('Customer Recovery Account', 'report', ignore_share_permissions=True):
        frappe.throw(_('Collection report access denied.'), frappe.PermissionError)
    result = run(dict(filters or {}))
    common = [dict(fieldname='amount', label=_('Qualifying Cash'), fieldtype='Currency', options='currency', width=150),
              dict(fieldname='currency', label=_('Currency'), fieldtype='Link', options='Currency', hidden=1)]
    if result['group_by']:
        columns = [dict(fieldname='dimension', label=_(result['group_by'].replace('_', ' ').title()), fieldtype='Data', width=230),
                   dict(fieldname='receipt_count', label=_('Distinct Receipts'), fieldtype='Int', width=130)] + common
    else:
        columns = [dict(fieldname='reference', label=_('Receipt'), fieldtype='Link', options='Payment Entry', width=170),
                   dict(fieldname='customer', label=_('Customer'), fieldtype='Link', options='Customer', width=180),
                   dict(fieldname='date', label=_('Posting Date'), fieldtype='Date', width=110),
                   dict(fieldname='historical_officer', label=_('Historical Officer'), fieldtype='Data', width=210),
                   dict(fieldname='payment_mode', label=_('Payment Mode'), fieldtype='Data', width=130)] + common
    # Plain fixed definitions only; no user-controlled HTML in report message.
    message = _('Current authorized portfolio; currently submitted receipts. Historical officer uses recorded assignment evidence. Page totals may differ from full filtered totals. Purpose groups partition cash. Distinct receipt counts across purpose groups are not additive.')
    summary = [dict(label=_('Filtered Qualifying Cash'), value=result['total_amount'], datatype='Currency', currency=result['currency']),
               dict(label=_('Distinct Receipts'), value=result['receipt_count'], datatype='Int'),
               dict(label=_('Filtered Rows'), value=result['total_rows'], datatype='Int')]
    return columns, result['records'], message, None, summary, 1
