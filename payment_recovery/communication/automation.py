"""Bounded event selection, internal reminders and outbox scheduler.

All automation flags default OFF. Jobs own their transactions. Source-derived
conditions are rechecked at queue and dispatch, not trusted from caller payloads.
"""
from datetime import datetime,timezone
from functools import wraps
from zoneinfo import ZoneInfo

import frappe
from payment_recovery.configuration.jobs import company_lock_name
from frappe.utils import now_datetime,add_to_date
from payment_recovery.communication import service as s, policy, outbox
from payment_recovery.communication.escalation import candidates,ESCALATION,RULE as ESCALATION_RULE,audit
from payment_recovery.forecasting.transactions import retry_job_transaction
from payment_recovery.recovery import get_settings
from payment_recovery.security.document_access import allowed_accounts
from payment_recovery.security.policies import can


def job_unit(function):
    """Retry whole DB units and release locks on every early/disabled return."""
    @retry_job_transaction
    @wraps(function)
    def run(*args,**kwargs):
        try:
            return function(*args,**kwargs)
        finally:
            frappe.db.rollback()
    return run


@job_unit
def queue_event(account_name,rule_name):
    if frappe.session.user!='Administrator':
        frappe.throw('Event automation requires scheduler context.',frappe.PermissionError)
    account,settings=s.authorize_account(account_name,lock=True)
    config=s.require_enabled(account.company,lock=True)
    if not config.enable_event_automation:
        return {'status':'DISABLED','queued':0}
    rule=frappe.get_doc(outbox.RULE,rule_name,for_update=True)
    template=frappe.get_doc(s.TEMPLATE,rule.template,for_update=True)
    if (template.disabled or not template.approved or template.company!=account.company
            or template.event_type!=rule.event_type):
        return {'status':'INELIGIBLE','queued':0}
    internal=template.channel=='Internal ToDo'
    if not (config.enable_internal_tasks if internal else config.enable_external_delivery):
        return {'status':'DISABLED','queued':0}
    if internal:
        if not can('record_followup',rule.recipient) or account.name not in allowed_accounts(rule.recipient):
            return {'status':'INELIGIBLE','queued':0}
        destination=rule.recipient
        contact=None
    else:
        outbox.adapters.get_provider(config)
        name=frappe.db.get_value(s.CONTACT,dict(recovery_account=account.name,channel=template.channel),'name')
        if not name:return {'status':'NO_CONSENT','queued':0}
        contact=frappe.get_doc(s.CONTACT,name,for_update=True)
        if not contact.consented or contact.opted_out:return {'status':'NO_CONSENT','queued':0}
        destination=policy.normalize_destination(template.channel,contact.get_password('destination'))
    slot=datetime.now(timezone.utc).astimezone(ZoneInfo(config.timezone)).date().isoformat()
    queued=0
    for candidate in candidates(account,settings,rule,lock=True):
        reference=candidate['reference']
        key=policy.event_key(account.company,account.name,template.event_type,reference,slot,
                             template.channel,template.version_hash)
        if frappe.db.sql('SELECT name FROM `tabRecovery Communication Message` WHERE event_key=%s FOR UPDATE',(key,)):
            continue
        commitment=reference if template.event_type in ('Upcoming Promise','Due Promise','Broken Promise','Installment Due','Installment Missed') else None
        body=policy.render_template(template.message_template,s.context_for(account,settings,commitment,lock=True))
        message=frappe.get_doc(dict(doctype=s.MESSAGE,recovery_account=account.name,
            company=account.company,customer=account.customer,event_key=key,event_type=template.event_type,
            event_reference=reference,event_slot=slot,channel=template.channel,template=template.name,
            template_version=template.version_hash,message_body=body,rule=rule.name,recipient=rule.recipient if internal else None,
            masked_destination=policy.mask_destination(template.channel,destination),
            contact_consent=contact.name if contact else None,contact_version=s.contact_version(template.channel,destination),
            status='Queued',created_by=frappe.session.user,created_on=now_datetime(),next_attempt_on=now_datetime(),attempts=0))
        s.save(message)
        s.audit(message,None,'Configured source event queued; no delivery claimed.')
        queued+=1
        if queued>=20:break
    frappe.db.commit()
    return {'status':'QUEUED','queued':queued}


@job_unit
def remind_escalation(name):
    if frappe.session.user!='Administrator':
        frappe.throw('Escalation reminders require scheduler context.',frappe.PermissionError)
    original=frappe.get_doc(ESCALATION,name)
    account,settings=s.authorize_account(original.recovery_account,lock=True)
    config=s.require_enabled(account.company,lock=True)
    if not config.enable_escalation or not config.enable_internal_tasks:
        return {'status':'DISABLED'}
    document=frappe.get_doc(ESCALATION,name,for_update=True)
    rule=frappe.get_doc(ESCALATION_RULE,document.rule)
    if (document.status=='Resolved' or rule.disabled or rule.company!=document.company
            or not document.next_reminder_on or document.next_reminder_on>now_datetime()):
        return {'status':'INELIGIBLE'}
    if not can('record_followup',document.assigned_to) or account.name not in allowed_accounts(document.assigned_to):
        return {'status':'RECIPIENT_REVOKED'}
    # No notification utility / email / assignment API: standard ToDo only.
    if not document.reminder_task or frappe.db.get_value('ToDo',document.reminder_task,'status')!='Open':
        task=frappe.get_doc(dict(doctype='ToDo',allocated_to=document.assigned_to,
            assigned_by=frappe.session.user,status='Open',date=now_datetime().date(),
            description=frappe._('Review an open recovery escalation in Recovery Communication Center.'))).insert(ignore_permissions=True)
        document.reminder_task=task.name
    document.next_reminder_on=add_to_date(now_datetime(),hours=rule.reminder_hours)
    s.save(document)
    audit(document,document.status,'Internal reminder checked; an open task is reused.')
    frappe.db.commit()
    return {'status':'REMINDED'}


def _cycle(config):
    result={'status':'SUCCESS','queued':0,'processed':0,'escalations':0,'reminders':0}
    cache=frappe.cache
    if config.enable_event_automation or config.enable_escalation:
        # Cursor wraps after the last account so large portfolios do not starve.
        key='pr-communication-cursor:'+frappe.local.site+':'+config.company
        last=cache.get_value(key) or ''
        accounts=frappe.get_list('Customer Recovery Account',filters={
            'company':config.company,'recovery_status':'Active','name':['>',last]},
            pluck='name',order_by='name asc',limit_page_length=20)
        rules=frappe.get_list(outbox.RULE,filters={'company':config.company,'disabled':0},
            pluck='name',order_by='name asc',limit_page_length=21) if config.enable_event_automation else []
        escalations=frappe.get_list(ESCALATION_RULE,filters={'company':config.company,'disabled':0},
            pluck='name',order_by='name asc',limit_page_length=21) if config.enable_escalation else []
        # Explicit bound, never silently ignore rules beyond the limit.
        if len(rules)>20 or len(escalations)>20:
            frappe.throw('Communication scheduler supports at most 20 active rules of each kind per company.')
        from payment_recovery.communication.escalation import preview_escalation,open_escalation
        for account in accounts:
            for rule in rules:
                result['queued']+=queue_event(account,rule)['queued']
            for rule in escalations:
                opened_count=0
                for candidate in preview_escalation(account,rule)['candidates']:
                    opened=open_escalation(account,rule,candidate['reference'],'Configured source event requires supervisor review.')
                    opened_count+=int(opened['status']=='OPEN')
                    result['escalations']+=int(opened['status']=='OPEN')
                    frappe.db.commit()
                    if opened_count>=20:break
        cache.set_value(key,accounts[-1] if len(accounts)==20 else '')
    if config.enable_internal_tasks or config.enable_external_delivery:
        channels=[]
        if config.enable_internal_tasks:channels.append('Internal ToDo')
        if config.enable_external_delivery:channels.extend(['WhatsApp','SMS','Email'])
        # Trusted scheduler capability: bounded company/channel-only queue read.
        # Future retries, exhausted failures and recent claims must not starve
        # eligible work by occupying the first batch forever.
        rows=frappe.db.sql("""SELECT name FROM `tabRecovery Communication Message`
            WHERE company=%s AND channel IN %s AND (rule IS NULL OR rule='' OR %s=1) AND (
                (status='Queued' AND (next_attempt_on IS NULL OR next_attempt_on<=%s))
                OR (status='Failed' AND next_attempt_on<=%s)
                OR (status='Sending' AND claimed_on<%s))
            ORDER BY modified ASC,name ASC LIMIT 50""",
            (config.company,tuple(channels),int(config.enable_event_automation),now_datetime(),now_datetime(),
             add_to_date(now_datetime(),minutes=-15)),as_dict=True)
        frappe.db.rollback()  # End enumeration snapshot before independent claims.
        for row in rows:
            outbox.retry_or_recover(row.name)
            outbox.dispatch_one(row.name)
            result['processed']+=1
    if config.enable_escalation and config.enable_internal_tasks:
        rows=frappe.get_list(ESCALATION,filters={'company':config.company,'status':['!=','Resolved'],
            'next_reminder_on':['<=',now_datetime()]},pluck='name',order_by='next_reminder_on asc',limit_page_length=50)
        frappe.db.rollback()
        for name in rows:
            remind_escalation(name);result['reminders']+=1
    return result


def scheduled_communication_cycle():
    settings=get_settings()
    config=s.get_policy(settings.company) if settings.enabled else None
    if not config or not config.enabled or not any(config.get(f) for f in (
            'enable_event_automation','enable_external_delivery','enable_internal_tasks','enable_escalation')):
        return {'status':'DISABLED'}
    if frappe.session.user!='Administrator':
        frappe.throw('Communication automation requires scheduler context.',frappe.PermissionError)
    # Outbox commits its claim before transport, so never retry the whole cycle.
    with frappe.cache.lock(company_lock_name('pr-communication-cycle:'+frappe.local.site),timeout=900,blocking_timeout=1):
        try:
            return _cycle(config)
        finally:
            frappe.db.rollback()
