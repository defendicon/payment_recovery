"""Bounded date/source-filtered sales evidence, with current native authorization."""
import frappe
from frappe import _
from frappe.utils import add_days, date_diff, getdate, today

from payment_recovery.configuration.scope import authorized_company
from payment_recovery.enforcement import access, policy
from payment_recovery.forecasting.settings import _integer
from payment_recovery.security.policies import require


@frappe.whitelist(methods=['GET'])
def get_history(filters=None):
    filters = frappe.parse_json(filters) if isinstance(filters,str) else filters
    if filters is None:
        filters = {}
    if not isinstance(filters,dict) or set(filters) - {
            'company','customer','sales_doctype','sales_document','outcome',
            'from_date','to_date','page','page_size'}:
        frappe.throw(_('Invalid sales history filters.'))
    require('view_audit')
    require('view_company_customers')
    if not frappe.has_permission(access.EVENT,'read',ignore_share_permissions=True):
        access.deny()
    access.reject_shares(access.EVENT,frappe.session.user)
    for field in ('company','customer','sales_doctype','sales_document','outcome','from_date','to_date'):
        value=filters.get(field)
        if value is not None and (not isinstance(value,str) or not value.strip() or len(value)>140):
            frappe.throw(_('Invalid sales history filter value.'))
    try:
        start = getdate(filters.get('from_date') or add_days(today(),-30))
        end = getdate(filters.get('to_date') or today())
    except (TypeError, ValueError):
        frappe.throw(_('Invalid sales history dates.'))
    if end < start or end > getdate(today()) or date_diff(end,start) > 30:
        frappe.throw(_('Choose at most 31 completed/current calendar days.'))
    page = _integer(filters.get('page',1),'Page',1,1000)
    size = _integer(filters.get('page_size',50),'Page Size',1,100)
    customer = filters.get('customer')
    if customer and (not isinstance(customer,str) or not frappe.has_permission(
            'Customer','read',doc=customer,ignore_share_permissions=True)):
        access.deny()
    doctype = filters.get('sales_doctype')
    if doctype and doctype not in policy.DOCUMENTS:
        frappe.throw(_('Choose a supported sales document type.'))
    if filters.get('sales_document') and not doctype:
        frappe.throw(_('Choose a document type before its document identity.'))
    if filters.get('outcome') and filters['outcome'] not in ('ALLOW','WARN','BLOCK','EXCEPTION'):
        frappe.throw(_('Invalid sales decision outcome.'))
    with authorized_company(filters.get('company')) as company:
        query = dict(company=company,decided_on=['between',[str(start)+' 00:00:00',str(end)+' 23:59:59.999999']])
        for field in ('customer','sales_doctype','sales_document','outcome'):
            if filters.get(field):
                query[field] = filters[field]
        candidates = frappe.get_all(access.EVENT,filters=query,fields=['name','company','customer',
            'sales_doctype','sales_document','outcome','mode','reason_codes','currency','exposure',
            'approved_limit','has_approved_limit','exception','actor','decided_on','action'],
            order_by='decided_on desc,name desc',limit_page_length=2001)
        if len(candidates)>2000:
            frappe.throw(_('Sales history source limit exceeded. Refine the date, customer or document filters.'))
        visible, memo = [], {}
        for row in candidates:
            key=(row.sales_doctype,row.sales_document,row.company,row.customer,row.outcome=='BLOCK')
            if key not in memo:
                memo[key]=access.source_allowed(row)
            if memo[key]:
                if not row.has_approved_limit:
                    row.approved_limit=None
                visible.append(row)
        return dict(company=company,total_rows=len(visible),page=page,page_size=size,
                    records=visible[(page-1)*size:page*size],accounting_writes=0)
