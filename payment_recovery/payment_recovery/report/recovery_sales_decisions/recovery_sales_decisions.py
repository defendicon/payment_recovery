"""Native bounded sales decision history; no mixed-currency totals."""
from frappe import _
from payment_recovery.enforcement.reporting import get_history


def execute(filters=None):
    result = get_history(filters)
    columns = [
        dict(fieldname='decided_on',label=_('Decided On'),fieldtype='Datetime',width=155),
        dict(fieldname='sales_doctype',label=_('Document Type'),fieldtype='Link',options='DocType',width=125),
        dict(fieldname='sales_document',label=_('Document'),fieldtype='Dynamic Link',options='sales_doctype',width=170),
        dict(fieldname='customer',label=_('Customer'),fieldtype='Link',options='Customer',width=160),
        dict(fieldname='outcome',label=_('Outcome'),fieldtype='Data',width=100),
        dict(fieldname='reason_codes',label=_('Conditions'),fieldtype='Data',width=220),
        dict(fieldname='currency',label=_('Currency'),fieldtype='Link',options='Currency',width=80),
        dict(fieldname='exposure',label=_('Exposure'),fieldtype='Currency',options='currency',width=120),
        dict(fieldname='approved_limit',label=_('Approved Limit'),fieldtype='Currency',options='currency',width=120),
        dict(fieldname='actor',label=_('Actor'),fieldtype='Link',options='User',width=170),
        dict(fieldname='action',label=_('Action'),fieldtype='Data',width=130),
    ]
    message = _('Decision attempts are historical evidence, not additive sales or cash totals. Showing page {0}; {1} authorized decisions match.').format(
        result['page'],result['total_rows'])
    return columns,result['records'],message
