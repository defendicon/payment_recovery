"""Transaction-owned, bounded outbox. Never invoke inside a caller transaction.

A durable Sending claim is committed before transport. Only explicit rejection
is retryable. Uncertain acceptance or abandoned claims become Unknown and are
never automatically resent. Native HTTP services do not call these job entries.
"""
import frappe
from frappe.utils import now_datetime, add_to_date, get_datetime
from payment_recovery.communication import service as s, adapters
from payment_recovery.communication.escalation import candidates
from payment_recovery.forecasting.transactions import retry_job_transaction
from payment_recovery.security.policies import can
from payment_recovery.security.document_access import allowed_accounts

RULE = 'Recovery Communication Rule'


def lock_scope(name):
    # Finalization must record an already attempted send even if the account
    # became inactive or automation was disabled while transport was in flight.
    from payment_recovery.recovery import get_settings
    account=frappe.get_doc('Customer Recovery Account',name,for_update=True)
    settings=get_settings(account.company)
    account.check_permission('read')
    if account.company!=settings.company:
        frappe.throw('Outbox company scope changed.',frappe.PermissionError)
    return account,settings


def internal_recipient(message, account):
    user = message.recipient
    if (not user or not can('record_followup',user)
            or account.name not in allowed_accounts(user)):
        frappe.throw('Internal recipient no longer has recovery scope.',frappe.PermissionError)
    return user


def live_context(message, account, settings):
    """A queue entry is a plan, not permission to contact a stale recipient."""
    if message.channel == 'Internal ToDo':
        destination = internal_recipient(message,account)
        template = frappe.get_doc(s.TEMPLATE,message.template,for_update=True)
        if (template.company != account.company or template.disabled or not template.approved
                or template.version_hash != message.template_version):
            frappe.throw('The approved template changed.')
    else:
        destination = s.current_contact(message,account)
    s.context_for(account,settings,lock=True)
    if message.rule:
        rule = frappe.get_doc(RULE,message.rule,for_update=True)
        if (rule.template != message.template or rule.event_type != message.event_type
                or message.event_reference not in {r['reference'] for r in candidates(account,settings,rule,lock=True)}):
            frappe.throw('The source communication event no longer applies.')
    return destination


@retry_job_transaction
def claim(message):
    if frappe.session.user != 'Administrator':
        frappe.throw('Outbox dispatch requires scheduler context.',frappe.PermissionError)
    original = frappe.get_doc(s.MESSAGE,message)
    account, settings = lock_scope(original.recovery_account)
    document = frappe.get_doc(s.MESSAGE,message,for_update=True)
    configuration = s.get_policy(account.company,lock=True)
    if not settings.enabled or not configuration or not configuration.enabled:
        return {'status':'DISABLED'}
    internal = document.channel == 'Internal ToDo'
    if not (configuration.enable_internal_tasks if internal else configuration.enable_external_delivery):
        return {'status':'DISABLED'}
    if document.rule and not configuration.enable_event_automation:
        return {'status':'DISABLED'}
    if document.status != 'Queued':
        return {'status':document.status.upper()}
    if document.next_attempt_on and get_datetime(document.next_attempt_on)>now_datetime():
        return {'status':'WAITING'}
    if account.recovery_status != 'Active':
        document.last_error_code='ACCOUNT_INACTIVE'
        s.transition(document,'Suppressed','Recovery account is no longer active.')
        frappe.db.commit()
        return {'status':'SUPPRESSED'}
    try:
        destination = live_context(document,account,settings)
    except (frappe.ValidationError,frappe.PermissionError,ValueError,frappe.DoesNotExistError):
        document.last_error_code = 'SOURCE_OR_CONSENT_CHANGED'
        s.transition(document,'Suppressed','Source eligibility, approved template or recipient changed.')
        frappe.db.commit()
        return {'status':'SUPPRESSED'}
    reason = s.frequency_reason(document,configuration)
    if reason:
        document.next_attempt_on=add_to_date(now_datetime(),minutes=60)
        document.last_error_code=reason
        s.save(document)
        frappe.db.commit()
        return {'status':'DEFERRED','reason':reason}
    if int(document.attempts)>=int(configuration.max_attempts):
        document.last_error_code='ATTEMPTS_EXHAUSTED'
        s.transition(document,'Suppressed','Maximum delivery attempts exhausted; manual review required.')
        frappe.db.commit()
        return {'status':'SUPPRESSED'}
    provider = None if internal else adapters.get_provider(configuration)
    document.attempts=int(document.attempts)+1
    document.claimed_on=now_datetime()
    document.initiated_on=document.initiated_on or document.claimed_on
    document.next_attempt_on=None
    document.last_error_code=None
    s.transition(document,'Sending','Durable dispatch claim; delivery remains unverified.')
    if internal:
        # Standard ToDo insertion has no email send. Keep its description generic:
        # the recovery document enforces current scope when the recipient opens it.
        task=frappe.get_doc(dict(doctype='ToDo',allocated_to=destination,assigned_by=frappe.session.user,
            description=frappe._('Review an assigned recovery communication in Recovery Communication Center.'),
            status='Open',date=now_datetime().date())).insert(ignore_permissions=True)
        document.task=task.name
        document.provider_reference='todo-'+task.name
        document.sent_on=now_datetime()
        s.transition(document,'Sent','Internal ToDo persisted; this is not a customer delivery receipt.')
        frappe.db.commit()
        return {'status':'SENT','task':task.name}
    # Do not pass database documents or credentials into adapters.
    payload=dict(key=document.event_key,channel=document.channel,destination=destination,body=document.message_body)
    frappe.db.commit()
    return {'status':'CLAIMED','provider':provider,'payload':payload}


@retry_job_transaction
def finish(message, outcome, reference=None):
    if frappe.session.user != 'Administrator':
        frappe.throw('Outbox finalization requires scheduler context.',frappe.PermissionError)
    original=frappe.get_doc(s.MESSAGE,message)
    lock_scope(original.recovery_account)
    document=frappe.get_doc(s.MESSAGE,message,for_update=True)
    if document.status != 'Sending':
        return {'status':document.status.upper()}
    if outcome == 'Sent':
        if not isinstance(reference,str) or not reference or len(reference)>140:
            outcome='Unknown'
        else:
            document.provider_reference=reference
            document.sent_on=now_datetime()
    if outcome == 'Failed':
        configuration=s.get_policy(document.company)
        document.last_error_code='PROVIDER_REJECTED'
        if int(document.attempts)<int(configuration.max_attempts):
            document.next_attempt_on=add_to_date(now_datetime(),minutes=min(1440,5*2**(int(document.attempts)-1)))
        else:
            document.last_error_code='ATTEMPTS_EXHAUSTED'
    if outcome == 'Unknown':
        document.last_error_code='ACCEPTANCE_UNKNOWN'
    s.transition(document,outcome,{
        'Sent':'Provider accepted the request; delivery remains unverified.',
        'Failed':'Provider explicitly rejected the request; bounded backoff applies.',
        'Unknown':'Acceptance could not be confirmed. Automatic resend is prohibited.'}[outcome])
    frappe.db.commit()
    return {'status':outcome.upper()}


def dispatch_one(message):
    """Job entry: transport is outside DB transactions and never inside retry."""
    try:
        result=claim(message)
        if result['status']!='CLAIMED':
            return result
        try:
            accepted=result['provider'].send(**result['payload'])
        except adapters.Rejected:
            return finish(message,'Failed')
        except Exception:
            # Never expose arbitrary provider exception text or assume a timeout
            # means the provider rejected a message.
            return finish(message,'Unknown')
        return finish(message,'Sent',accepted.reference)
    finally:
        frappe.db.rollback()  # Also end read-only/disabled/waiting transactions.


@retry_job_transaction
def retry_or_recover(message):
    if frappe.session.user != 'Administrator':
        frappe.throw('Outbox recovery requires scheduler context.',frappe.PermissionError)
    original=frappe.get_doc(s.MESSAGE,message)
    lock_scope(original.recovery_account)
    document=frappe.get_doc(s.MESSAGE,message,for_update=True)
    configuration=s.get_policy(document.company)
    if document.status=='Sending' and document.claimed_on and get_datetime(document.claimed_on)<add_to_date(now_datetime(),minutes=-15):
        document.last_error_code='ABANDONED_CLAIM'
        s.transition(document,'Unknown','Abandoned dispatch claim; reconcile before any new contact.')
    elif (configuration and configuration.enabled and document.status=='Failed' and document.next_attempt_on
            and get_datetime(document.next_attempt_on)<=now_datetime()
            and int(document.attempts)<int(configuration.max_attempts)):
        s.transition(document,'Queued','Explicitly rejected delivery scheduled for bounded retry.')
    frappe.db.commit()
