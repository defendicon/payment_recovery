"""Bounded role-scoped communication and SLA dashboard reads."""
from payment_recovery.configuration.scope import company_endpoint
import frappe
from frappe.utils import get_datetime,now_datetime
from payment_recovery.communication import service,policy
from payment_recovery.communication.escalation import ESCALATION
from payment_recovery.forecasting.settings import _integer
from payment_recovery.recovery import get_settings
from payment_recovery.security.policies import require,can,can_access_company


@frappe.whitelist()
@company_endpoint()
def get_center(customer=None,status=None,channel=None,start=0, company=None):
    require('view_dashboard')
    settings=get_settings()
    if not settings.enabled or not can_access_company(settings.company):
        frappe.throw('Communication company access denied.',frappe.PermissionError)
    start=_integer(start,'Page offset',0,10000)
    if status and status not in policy.STATES:
        frappe.throw('Invalid message status.')
    if channel and channel not in policy.CHANNELS:
        frappe.throw('Invalid message channel.')
    configuration=service.get_policy(settings.company)
    if not configuration or not configuration.enabled:
        return {'status':'DISABLED','can_manage':can('manage_settings')}
    filters={'company':settings.company}
    if customer:
        accounts=frappe.get_list('Customer Recovery Account',filters={
            'company':settings.company,'customer':customer},pluck='name',limit_page_length=2)
        if len(accounts)!=1:
            frappe.throw('Customer recovery scope access denied.',frappe.PermissionError)
        filters['recovery_account']=accounts[0]
    escalation_filters=dict(filters)
    if status:filters['status']=status
    if channel:filters['channel']=channel
    rows=frappe.get_list(service.MESSAGE,filters=filters,
        fields=['name','customer','channel','status','created_on','masked_destination','last_error_code'],
        order_by='created_on desc,name desc',limit_start=start,limit_page_length=21)
    escalations=frappe.get_list(ESCALATION,filters={**escalation_filters,'status':['!=','Resolved']},
        fields=['name','customer','status','assigned_to','due_on'],order_by='due_on asc,name asc',limit_page_length=50)
    now=now_datetime()
    for row in escalations:row.sla_breached=bool(row.due_on and get_datetime(row.due_on)<now)
    templates=frappe.get_list(service.TEMPLATE,filters={'company':settings.company,'disabled':0,
        'approved':1,'event_type':'Manual'},fields=['name','title','channel','language'],
        order_by='title asc,name asc',limit_page_length=100) if can('record_followup') else []
    rules=frappe.get_list('Recovery Escalation Rule',filters={'company':settings.company,'disabled':0},
        fields=['name','title','event_type'],order_by='title asc,name asc',limit_page_length=100) if (
            can('record_followup') and configuration.enable_escalation) else []
    return {'status':'READY','escalation_rules':rules,'messages':rows[:20],'has_more':len(rows)>20,'start':start,
        'escalations':escalations,'escalation_limit':50,'templates':templates,
        'recovery_account':escalation_filters.get('recovery_account'),
        'can_record':can('record_followup'),'can_manage':can('manage_settings'),
        'escalation_enabled':bool(configuration.enable_escalation)}


@frappe.whitelist()
@company_endpoint()
def search_customers(search='',page=1,page_size=20, company=None):
    require('view_dashboard')
    settings=get_settings()
    if not settings.enabled or not can_access_company(settings.company):
        frappe.throw('Communication company access denied.',frappe.PermissionError)
    if not isinstance(search,str) or len(search)>140:
        frappe.throw('Invalid customer search.')
    page=_integer(page,'Page',1,500)
    page_size=_integer(page_size,'Page size',1,50)
    rows=frappe.get_list('Customer Recovery Account',filters={'company':settings.company},
        or_filters=[['customer','like','%'+search.strip()+'%'],['customer_name','like','%'+search.strip()+'%']],
        fields=['customer','customer_name'],order_by='customer_name asc,customer asc',
        limit_start=(page-1)*page_size,limit_page_length=page_size+1)
    return {'records':[dict(name=row.customer,customer_name=row.customer_name) for row in rows[:page_size]],
            'has_next':len(rows)>page_size}
