"""Independent, scoped internal escalation lifecycle; never sends a message."""
from hashlib import sha256

from payment_recovery.configuration.scope import company_endpoint
import frappe
from frappe.utils import today,getdate,now_datetime,add_to_date
from payment_recovery.communication.service import (
    atomic,save,text,authorize_account,require_enabled,
)
from payment_recovery.security.policies import can
from payment_recovery.security.document_access import allowed_accounts
from payment_recovery.recovery import get_customer_balance,get_exclusion_reason
from payment_recovery.commitments.service import money

RULE = 'Recovery Escalation Rule'
ESCALATION = 'Recovery Escalation'
EVENT = 'Recovery Escalation Event'
ESCALATION_EVENTS = ('Upcoming Promise','Due Promise','Broken Promise','Overdue Follow-up',
    'Installment Due','Installment Missed','Risk Threshold','Inactivity','High Priority')
PRIORITY = {'Low':1,'Normal':2,'Medium':2,'High':3,'Critical':4}
SEVERITY = {'Review':1,'Warning':2,'High':3,'Critical':4}
MAX_SOURCE_RECORDS=2000


def candidates(account,settings,rule,lock=False):
    """Re-evaluate real source conditions; caller cannot supply risk/age/amount."""
    if rule.company != account.company or rule.disabled:
        return []
    live = get_customer_balance(settings,account.customer,lock=lock)
    if (not live or live.disabled or get_exclusion_reason(live,settings)
            or money(live.outstanding) < money(rule.min_outstanding or 0)
            or money(live.outstanding) <= 0):
        return []
    if rule.priority != 'Any' and PRIORITY.get(account.priority,0) < PRIORITY[rule.priority]:
        return []
    current = getdate(today())
    last = getdate(account.last_followup_date or account.creation)
    idle = max(0,(current-last).days)
    if idle < rule.inaction_days:
        return []
    promises=[]
    if rule.event_type in ('Upcoming Promise','Due Promise','Broken Promise','Installment Due','Installment Missed') or rule.min_missed_promises:
        promises = frappe.qb.get_query('Customer Payment Commitment',ignore_permissions=False,for_update=lock,filters={
            'company':account.company,'customer':account.customer,'recovery_account':account.name,
            'commitment_status':['in',['Upcoming','Due Today','Partially Paid','Broken Promise','Partially Paid - Overdue']]},
            fields=['name','promised_date','remaining_amount','commitment_type'],
            order_by='name asc',limit=MAX_SOURCE_RECORDS+1).run(as_dict=True)
        if len(promises)>MAX_SOURCE_RECORDS:
            frappe.throw('Communication source exceeds 2000 active promises for one account; review the workload before automation.')
    missed = [p for p in promises if p.promised_date and getdate(p.promised_date)<current and money(p.remaining_amount)>0]
    if len(missed) < rule.min_missed_promises:
        return []
    risks = []
    if rule.event_type == 'Risk Threshold' or rule.risk_severity != 'Any':
        risks = frappe.qb.get_query('Credit Risk Register',ignore_permissions=False,for_update=lock,filters={
            'company':account.company,'customer':account.customer,'risk_status':'Open'},
            fields=['name','severity','first_detected_on'],order_by='name asc',limit=MAX_SOURCE_RECORDS+1).run(as_dict=True)
        if len(risks)>MAX_SOURCE_RECORDS:
            frappe.throw('Communication source exceeds 2000 open risks for one customer; review the workload before automation.')
        risks = [r for r in risks if SEVERITY.get(r.severity,0) >= SEVERITY.get(rule.risk_severity,1)]
        if not risks:
            return []
    result = []
    if rule.event_type in ('Upcoming Promise','Due Promise','Broken Promise','Installment Due','Installment Missed'):
        for promise in promises:
            if not promise.promised_date or money(promise.remaining_amount)<=0:
                continue
            delta = (current-getdate(promise.promised_date)).days
            event = rule.event_type
            eligible = ((event == 'Upcoming Promise' and -rule.due_within_days <= delta < 0)
                or (event in ('Due Promise','Installment Due') and delta==0)
                or (event in ('Broken Promise','Installment Missed') and delta>0))
            if event.startswith('Installment') and promise.commitment_type != 'Recurring Installment':
                continue
            if eligible:
                result.append(dict(reference=promise.name,age_days=max(0,delta)))
    elif rule.event_type == 'Overdue Follow-up':
        if account.next_followup_date and getdate(account.next_followup_date)<current:
            result.append(dict(reference=account.name,age_days=(current-getdate(account.next_followup_date)).days))
    elif rule.event_type == 'Inactivity':
        result.append(dict(reference=account.name,age_days=idle))
    elif rule.event_type == 'High Priority':
        if PRIORITY.get(account.priority,0)>=3:
            result.append(dict(reference=account.name,age_days=idle))
    elif rule.event_type == 'Risk Threshold':
        result.extend(dict(reference=r.name,age_days=max(0,(current-getdate(r.first_detected_on)).days))
                      for r in risks if r.first_detected_on)
    return [row for row in result if row['age_days'] >= rule.min_age_days]


def audit(document,previous,reason):
    save(frappe.get_doc(dict(doctype=EVENT,escalation=document.name,
        recovery_account=document.recovery_account,company=document.company,customer=document.customer,
        previous_status=previous,new_status=document.status,actor=frappe.session.user,
        recorded_on=now_datetime(),reason=text(reason))))


@frappe.whitelist()
@company_endpoint()
def preview_escalation(recovery_account,rule, company=None):
    account,settings=authorize_account(recovery_account)
    configuration=require_enabled(account.company)
    if not configuration.enable_escalation:
        return {'status':'DISABLED','candidates':[]}
    document=frappe.get_doc(RULE,rule)
    document.check_permission('read')
    return {'status':'PREVIEW','candidates':candidates(account,settings,document)}


@frappe.whitelist(methods=['POST'])
@company_endpoint()
def open_escalation(recovery_account,rule,reference,reason, company=None):
    reason=text(reason)
    with atomic():
        account,settings=authorize_account(recovery_account,lock=True)
        configuration=require_enabled(account.company,lock=True)
        if not configuration.enable_escalation:
            frappe.throw('Internal escalation is disabled.')
        document=frappe.get_doc(RULE,rule,for_update=True)
        document.check_permission('read')
        if (not can('record_followup',document.escalation_owner)
                or not can('view_company_customers',document.escalation_owner)
                or account.name not in allowed_accounts(document.escalation_owner)):
            frappe.throw('Escalation recipient cannot access this recovery account.')
        if reference not in {row['reference'] for row in candidates(account,settings,document,lock=True)}:
            frappe.throw('Escalation condition no longer applies.')
        key=sha256(('\0'.join([account.company,account.name,document.name,document.event_type,reference])).encode()).hexdigest()
        existing=frappe.db.sql('SELECT name FROM `tabRecovery Escalation` WHERE escalation_key=%s FOR UPDATE',(key,),as_dict=True)
        if existing:
            result=frappe.get_doc(ESCALATION,existing[0].name)
            result.check_permission('read')
            return {'status':'ALREADY_EXISTS','escalation':result.name}
        result=save(frappe.get_doc(dict(doctype=ESCALATION,recovery_account=account.name,
            company=account.company,customer=account.customer,rule=document.name,event_type=document.event_type,
            event_reference=reference,escalation_key=key,status='Open',assigned_to=document.escalation_owner,
            opened_by=frappe.session.user,opened_on=now_datetime(),reason=reason,
            due_on=add_to_date(now_datetime(),hours=document.sla_hours),
            next_reminder_on=add_to_date(now_datetime(),hours=document.reminder_hours))))
        audit(result,None,reason)
        return {'status':'OPEN','escalation':result.name}


@frappe.whitelist(methods=['POST'])
@company_endpoint()
def review_escalation(escalation,action,reason, company=None):
    if action not in ('Acknowledge','Resolve','Reopen'):
        frappe.throw('Invalid escalation action.')
    reason=text(reason)
    with atomic():
        original=frappe.get_doc(ESCALATION,escalation)
        original.check_permission('read')
        account,settings=authorize_account(original.recovery_account,lock=True)
        document=frappe.get_doc(ESCALATION,escalation,for_update=True)
        document.check_permission('read')
        configuration=require_enabled(account.company,lock=True)
        if not configuration.enable_escalation:
            frappe.throw('Internal escalation is disabled.')
        if (frappe.session.user != document.assigned_to
                and not can('view_company_customers')):
            frappe.throw('Only the assigned recipient or scoped supervisor may review.',frappe.PermissionError)
        allowed={'Acknowledge':{'Open'},'Resolve':{'Open','Acknowledged'},'Reopen':{'Resolved'}}
        if document.status not in allowed[action]:
            frappe.throw('Invalid escalation lifecycle transition.')
        previous=document.status
        document.status={'Acknowledge':'Acknowledged','Resolve':'Resolved','Reopen':'Open'}[action]
        if action=='Acknowledge':
            document.acknowledged_by=frappe.session.user;document.acknowledged_on=now_datetime()
        if action=='Resolve':
            document.resolved_by=frappe.session.user;document.resolved_on=now_datetime()
        if action=='Reopen':
            rule=frappe.get_doc(RULE,document.rule)
            rule.check_permission('read')
            if document.event_reference not in {row['reference'] for row in candidates(account,settings,rule,lock=True)}:
                frappe.throw('Escalation condition no longer applies.')
            document.acknowledged_by=None;document.acknowledged_on=None
            document.resolved_by=None;document.resolved_on=None
            document.due_on=add_to_date(now_datetime(),hours=rule.sla_hours)
        save(document);audit(document,previous,reason)
        return {'status':document.status.upper(),'escalation':document.name}


@frappe.whitelist()
@company_endpoint()
def get_escalation_actions(escalation, company=None):
    document=frappe.get_doc(ESCALATION,escalation)
    document.check_permission('read')
    from payment_recovery.recovery import get_settings
    from payment_recovery.communication.service import get_policy
    settings=get_settings();configuration=get_policy(document.company)
    if (not can('record_followup') or not settings.enabled or not configuration
            or not configuration.enabled or not configuration.enable_escalation
            or frappe.db.get_value('Customer Recovery Account',document.recovery_account,'recovery_status')!='Active'
            or (frappe.session.user!=document.assigned_to and not can('view_company_customers'))):
        return []
    return {'Open':['Acknowledge','Resolve'],'Acknowledged':['Resolve'],'Resolved':['Reopen']}[document.status]
