"""Scoped manual communication and immutable transition audit.

No transport is invoked here. Callers own the transaction. Communication policy
must be explicitly enabled; a draft or click-to-chat never proves delivery.
"""
from contextlib import contextmanager
from hashlib import sha256
from uuid import uuid4
from urllib.parse import urlencode

from payment_recovery.configuration.scope import company_endpoint
import frappe
from frappe.model import get_permitted_fields
from frappe.utils import now_datetime

from payment_recovery.communication import policy
from payment_recovery.communication.access import company_allowed, deny
from payment_recovery.communication.documents import AUTHORIZED
from payment_recovery.recovery import get_settings, get_customer_balance, get_exclusion_reason
from payment_recovery.security.policies import require_account, require, can

POLICY = 'Recovery Communication Policy'
TEMPLATE = 'Recovery Communication Template'
CONTACT = 'Recovery Contact Consent'
MESSAGE = 'Recovery Communication Message'
EVENT = 'Recovery Communication Event'


@contextmanager
def atomic():
    point = 'communication_' + uuid4().hex
    frappe.db.savepoint(point)
    try:
        yield
    except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
        raise  # Owner must roll back/restart; a deadlock can destroy savepoints.
    except Exception:
        frappe.db.rollback(save_point=point)
        raise


def save(document):
    token = AUTHORIZED.set(document)
    try:
        if document.is_new():
            document.insert(ignore_permissions=True)
        else:
            document.save(ignore_permissions=True)
    finally:
        AUTHORIZED.reset(token)
    return document


def text(value, maximum=1000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        frappe.throw('Enter a valid communication reason or reference.')
    return value.strip()


def authorize_account(name, lock=False):
    settings = get_settings()
    account = frappe.get_doc('Customer Recovery Account', name, for_update=lock)
    require_account(account, 'record_followup')
    account.check_permission('read')
    if not settings.enabled or account.company != settings.company or account.recovery_status != 'Active':
        deny()
    return account, settings


def get_policy(company, lock=False):
    name = frappe.db.get_value(POLICY, {'company':company}, 'name')
    if not name:
        return None
    document=frappe.get_doc(POLICY,name,for_update=lock)
    return document if document.company==company else None


def require_enabled(company, lock=False):
    configuration = get_policy(company,lock=lock)
    if not configuration or not configuration.enabled:
        frappe.throw('Recovery communication is disabled.')
    return configuration


def contact_version(channel, destination):
    return sha256((channel + '\0' + destination).encode()).hexdigest()


def native_destination(customer, channel, field, lock=False):
    """Use the primary Contact rather than a stale denormalized Customer cache."""
    permitted = set(get_permitted_fields('Customer',user=frappe.session.user,permission_type='read'))
    if field not in permitted:
        deny()
    value = customer.get(field)
    if field in ('mobile_no','email_id') and customer.customer_primary_contact:
        contact = frappe.get_doc('Contact',customer.customer_primary_contact,for_update=lock)
        contact.check_permission('read')
        if field not in get_permitted_fields('Contact',user=frappe.session.user,permission_type='read'):
            deny()
        if not any(row.link_doctype == 'Customer' and row.link_name == customer.name for row in contact.links):
            frappe.throw('Primary contact is not linked to this customer.')
        if contact.unsubscribed:
            frappe.throw('The approved contact is unsubscribed.')
        value = contact.get(field)
    return policy.normalize_destination(channel,value)


def audit(message, previous, reason):
    save(frappe.get_doc(dict(doctype=EVENT, message=message.name,
        recovery_account=message.recovery_account, company=message.company, customer=message.customer,
        previous_status=previous, new_status=message.status, actor=frappe.session.user,
        recorded_on=now_datetime(), reason=text(reason))))


def transition(message, status, reason):
    if not policy.transition_allowed(message.status, status):
        frappe.throw('Invalid communication status transition.')
    previous = message.status
    message.status = status
    save(message)
    audit(message, previous, reason)


@frappe.whitelist(methods=['POST'])
@company_endpoint()
def approve_template(template, company=None):
    require('manage_settings')
    document = frappe.get_doc(TEMPLATE, template, for_update=True)
    if not company_allowed(document.company, frappe.session.user, manage=True):
        deny()
    document.check_permission('read')
    if frappe.session.user in {document.owner,document.content_author or document.modified_by}:
        frappe.throw('Template approval requires an independent reviewer.', frappe.PermissionError)
    if document.disabled:
        frappe.throw('Disabled templates cannot be approved.')
    document.approved = 1
    document.approved_by = frappe.session.user
    document.approved_on = now_datetime()
    save(document)
    return {'status':'APPROVED','template':document.name,'version':document.version_hash}


@frappe.whitelist(methods=['POST'])
@company_endpoint()
def record_contact(recovery_account, channel, contact_field, consented, opted_out, reason, company=None):
    """Record explicit consent for an approved native Customer contact field."""
    from payment_recovery.forecasting.settings import _integer
    consented = _integer(consented, 'Consent', 0, 1)
    opted_out = _integer(opted_out, 'Opt Out', 0, 1)
    reason = text(reason)
    if channel not in policy.CHANNELS or channel == 'Internal ToDo':
        frappe.throw('Choose a customer communication channel.')
    allowed = {'Email': {'email_id'}, 'WhatsApp': {'mobile_no','custom_secondary_mobile_number'},
               'SMS': {'mobile_no','custom_secondary_mobile_number'}}[channel]
    with atomic():
        account, settings = authorize_account(recovery_account, lock=True)
        require_enabled(account.company,lock=True)
        if contact_field not in allowed or contact_field not in get_permitted_fields('Customer',
                user=frappe.session.user, permission_type='read'):
            deny()
        customer = frappe.get_doc('Customer', account.customer)
        customer.check_permission('read')
        try:
            destination = native_destination(customer,channel,contact_field,lock=True)
        except ValueError as exc:
            frappe.throw(str(exc))
        key = sha256((account.name + '\0' + channel).encode()).hexdigest()
        existing = frappe.db.get_value(CONTACT, {'consent_key':key}, 'name')
        document = frappe.get_doc(CONTACT, existing) if existing else frappe.new_doc(CONTACT)
        previous = ('Opted Out' if document.opted_out else 'Consented' if document.consented else 'No Consent') if existing else ''
        document.update(dict(recovery_account=account.name, company=account.company, customer=account.customer,
            channel=channel, consent_key=key, destination=destination,
            masked_destination=policy.mask_destination(channel,destination), consented=consented,
            opted_out=opted_out, recorded_by=frappe.session.user, recorded_on=now_datetime(), reason=reason))
        save(document)
        save(frappe.get_doc(dict(doctype=EVENT, contact_consent=document.name,
            recovery_account=account.name,company=account.company,customer=account.customer,
            previous_status=previous,new_status='Opted Out' if opted_out else 'Consented' if consented else 'No Consent',
            actor=frappe.session.user,recorded_on=now_datetime(),reason=reason)))
        return {'status':'RECORDED','contact':document.name,'masked_destination':document.masked_destination}


def context_for(account, settings, commitment=None, lock=False):
    live = get_customer_balance(settings, account.customer,lock=lock)
    if not live or get_exclusion_reason(live, settings) or live.disabled or live.outstanding <= 0:
        frappe.throw('Customer is not eligible for a recovery communication.')
    result = dict(customer_name=account.customer_name or account.customer, company=account.company,
        currency=frappe.db.get_value('Company',account.company,'default_currency'),
        outstanding=f'{live.outstanding:.2f}', agreed_payment='', due_date='', promise_status='',
        officer_name=(frappe.db.get_value('User',account.assigned_user,'full_name') or account.assigned_user) if account.assigned_user else '', next_followup_date=str(account.next_followup_date or ''))
    if commitment:
        promise = frappe.get_doc('Customer Payment Commitment', commitment)
        promise.check_permission('read')
        if promise.recovery_account != account.name or promise.company != account.company or promise.customer != account.customer:
            deny()
        result.update(agreed_payment=f'{promise.remaining_amount:.2f}', due_date=str(promise.promised_date),
                      promise_status=promise.commitment_status)
    return result


def prepare_manual(account, settings, template, commitment=None, lock_policy=False):
    require_enabled(account.company,lock=lock_policy)
    document = frappe.get_doc(TEMPLATE, template)
    document.check_permission('read')
    if document.company != account.company or document.disabled or not document.approved or document.event_type != 'Manual':
        frappe.throw('Choose an approved manual template in this company.')
    if document.channel == 'Internal ToDo':
        frappe.throw('Internal task communication is not available through manual customer messages.')
    name = frappe.db.get_value(CONTACT, dict(recovery_account=account.name, channel=document.channel), 'name')
    if not name:
        frappe.throw('An approved contact and explicit consent are required.')
    contact = frappe.get_doc(CONTACT, name)
    contact.check_permission('read')
    if not contact.consented or contact.opted_out:
        frappe.throw('Customer consent is absent or opted out.')
    try:
        destination = policy.normalize_destination(document.channel, contact.get_password('destination'))
        body = policy.render_template(document.message_template, context_for(account,settings,commitment,lock=lock_policy))
    except ValueError as exc:
        frappe.throw(str(exc))
    return document, contact, destination, body


@frappe.whitelist()
@company_endpoint()
def preview_manual(recovery_account, template, commitment=None, company=None):
    account, settings = authorize_account(recovery_account)
    document, contact, destination, body = prepare_manual(account,settings,template,commitment)
    return {'status':'PREVIEW','body':body,'channel':document.channel,
            'masked_destination':contact.masked_destination,'template_version':document.version_hash}


@frappe.whitelist(methods=['POST'])
@company_endpoint()
def create_manual_draft(recovery_account, template, request_id, commitment=None, company=None):
    request_id = text(request_id,140)
    with atomic():
        account, settings = authorize_account(recovery_account, lock=True)
        document, contact, destination, body = prepare_manual(account,settings,template,commitment,lock_policy=True)
        key = policy.event_key(account.company,account.name,'Manual',commitment or account.name,
                               request_id,document.channel,document.version_hash)
        existing = frappe.db.sql('SELECT name FROM `tabRecovery Communication Message` WHERE event_key=%s FOR UPDATE',
                                 (key,),as_dict=True)
        if existing:
            message = frappe.get_doc(MESSAGE,existing[0].name)
            message.check_permission('read')
            return {'status':'ALREADY_EXISTS','message':message.name}
        message = frappe.get_doc(dict(doctype=MESSAGE,recovery_account=account.name,
            company=account.company,customer=account.customer,event_key=key,event_type='Manual',
            event_reference=commitment or account.name,event_slot=request_id,channel=document.channel,
            template=document.name,template_version=document.version_hash,message_body=body,
            masked_destination=contact.masked_destination,contact_consent=contact.name,
            contact_version=contact_version(document.channel,destination),status='Draft',
            created_by=frappe.session.user,created_on=now_datetime(),attempts=0))
        save(message)
        audit(message,None,'Manual message draft created; nothing sent.')
        return {'status':'DRAFT','message':message.name}


def current_contact(message, account):
    """Recheck consent, scope and the native contact; a stale draft cannot retarget."""
    contact = frappe.get_doc(CONTACT,message.contact_consent,for_update=True)
    contact.check_permission('read')
    if (contact.company != account.company or contact.customer != account.customer
            or contact.recovery_account != account.name or contact.channel != message.channel
            or not contact.consented or contact.opted_out):
        frappe.throw('Customer consent is absent, changed or opted out.')
    destination = policy.normalize_destination(message.channel,contact.get_password('destination'))
    if contact_version(message.channel,destination) != message.contact_version:
        frappe.throw('The approved contact changed; create a new draft.')
    customer = frappe.get_doc('Customer',account.customer,for_update=True)
    customer.check_permission('read')
    if customer.disabled:
        frappe.throw('The customer is disabled.')
    fields = ('email_id',) if message.channel == 'Email' else ('mobile_no','custom_secondary_mobile_number')
    permitted = set(get_permitted_fields('Customer',user=frappe.session.user,permission_type='read'))
    approved = []
    for field in fields:
        if field not in permitted:
            continue
        try:
            approved.append(native_destination(customer,message.channel,field,lock=True))
        except ValueError:
            continue
    if destination not in approved:
        frappe.throw('The native customer contact changed; reconfirm consent.')
    template = frappe.get_doc(TEMPLATE,message.template,for_update=True)
    template.check_permission('read')
    if (template.company != account.company or template.disabled or not template.approved
            or template.version_hash != message.template_version):
        frappe.throw('The approved template changed; create a new draft.')
    return destination


def frequency_reason(message, configuration):
    from datetime import datetime, timezone, timedelta
    from zoneinfo import ZoneInfo
    from frappe.utils import get_datetime, get_system_timezone
    instant = datetime.now(timezone.utc)
    local = instant.astimezone(ZoneInfo(configuration.timezone))
    start = local.replace(hour=0,minute=0,second=0,microsecond=0)
    end = start + timedelta(days=1)
    storage_zone = ZoneInfo(get_system_timezone())
    rows = frappe.db.sql('''SELECT
        COALESCE(SUM(CASE WHEN initiated_on >= %s AND initiated_on < %s THEN 1 ELSE 0 END),0) AS total,
        MAX(initiated_on) AS last_contact
        FROM `tabRecovery Communication Message`
        WHERE recovery_account=%s AND channel=%s AND initiated_on IS NOT NULL FOR UPDATE''',
        (start.astimezone(storage_zone).replace(tzinfo=None),end.astimezone(storage_zone).replace(tzinfo=None),
         message.recovery_account,message.channel),as_dict=True)
    row = rows[0]
    previous = get_datetime(row.last_contact).replace(tzinfo=storage_zone) if row.last_contact else None
    return policy.suppression_reason(channel=message.channel,consent=True,opted_out=False,
        instant=instant,timezone_name=configuration.timezone,
        quiet_start=configuration.quiet_start or None,quiet_end=configuration.quiet_end or None,
        sent_today=int(row.total),daily_limit=int(configuration.daily_limit),last_contact=previous,
        cooldown_minutes=int(configuration.cooldown_minutes))


@frappe.whitelist(methods=['POST'])
@company_endpoint()
def initiate_manual(message, company=None):
    """Return a user-operated compose link; record Initiated, never Sent."""
    with atomic():
        original = frappe.get_doc(MESSAGE,message)
        original.check_permission('read')
        account, settings = authorize_account(original.recovery_account,lock=True)
        document = frappe.get_doc(MESSAGE,message,for_update=True)
        document.check_permission('read')
        if document.recovery_account != account.name or document.event_type != 'Manual':
            deny()
        configuration = require_enabled(account.company,lock=True)
        destination = current_contact(document,account)
        context_for(account,settings,lock=True)  # Revalidate live eligibility before a new contact.
        if document.status == 'Draft':
            reason = frequency_reason(document,configuration)
            if reason:
                return {'status':'SUPPRESSED','reason':reason,'message':document.name}
            document.initiated_on = now_datetime()
            transition(document,'Initiated','User requested a compose link; delivery is unverified.')
        elif document.status != 'Initiated':
            frappe.throw('This message cannot be initiated.')
        if document.channel == 'WhatsApp':
            url = 'https://wa.me/' + destination[1:] + '?' + urlencode({'text':document.message_body})
        elif document.channel == 'Email':
            url = 'mailto:' + destination + '?' + urlencode({'body':document.message_body})
        elif document.channel == 'SMS':
            url = 'sms:' + destination + '?' + urlencode({'body':document.message_body})
        else:
            frappe.throw('Unsupported manual communication channel.')
        return {'status':'INITIATED','message':document.name,'compose_url':url,
                'delivery_verified':False}


@frappe.whitelist(methods=['POST'])
@company_endpoint()
def acknowledge_manual(message, reason, company=None):
    with atomic():
        original = frappe.get_doc(MESSAGE,message)
        original.check_permission('read')
        account, settings = authorize_account(original.recovery_account,lock=True)
        document = frappe.get_doc(MESSAGE,message,for_update=True)
        document.check_permission('read')
        if document.recovery_account != account.name or document.event_type != 'Manual':
            deny()
        require_enabled(account.company,lock=True)
        if document.status == 'Acknowledged':
            return {'status':'ALREADY_ACKNOWLEDGED','message':document.name}
        document.acknowledged_on = now_datetime()
        transition(document,'Acknowledged',text(reason))
        return {'status':'ACKNOWLEDGED','message':document.name}


@frappe.whitelist(methods=['POST'])
@company_endpoint()
def queue_manual(message, company=None):
    """Explicit provider send request; availability does not activate delivery."""
    with atomic():
        original=frappe.get_doc(MESSAGE,message)
        original.check_permission('read')
        account,settings=authorize_account(original.recovery_account,lock=True)
        document=frappe.get_doc(MESSAGE,message,for_update=True)
        document.check_permission('read')
        configuration=require_enabled(account.company,lock=True)
        if not configuration.enable_external_delivery:
            frappe.throw('External delivery is disabled.')
        from payment_recovery.communication.adapters import get_provider
        get_provider(configuration)
        if document.event_type!='Manual' or document.channel=='Internal ToDo':
            deny()
        if document.status=='Queued':return {'status':'ALREADY_QUEUED','message':document.name}
        if document.status!='Draft':
            frappe.throw('Only an uninitiated manual draft may request provider delivery.')
        current_contact(document,account)
        context_for(account,settings,lock=True)
        document.next_attempt_on=now_datetime()
        transition(document,'Queued','Authorized user explicitly requested provider delivery.')
        return {'status':'QUEUED','message':document.name}


@frappe.whitelist(methods=['POST'])
@company_endpoint()
def cancel_message(message,reason, company=None):
    reason=text(reason)
    with atomic():
        original=frappe.get_doc(MESSAGE,message)
        original.check_permission('read')
        account,settings=authorize_account(original.recovery_account,lock=True)
        document=frappe.get_doc(MESSAGE,message,for_update=True)
        document.check_permission('read')
        if document.status=='Cancelled':return {'status':'ALREADY_CANCELLED'}
        if document.status not in ('Draft','Initiated','Queued'):
            frappe.throw('Only unclaimed messages may be cancelled.')
        document.next_attempt_on=None
        transition(document,'Cancelled',reason)
        return {'status':'CANCELLED'}


@frappe.whitelist()
@company_endpoint()
def get_message_actions(message, company=None):
    document=frappe.get_doc(MESSAGE,message)
    document.check_permission('read')
    # An auditor can inspect the message, with no mutation controls.
    if (not can('record_followup') or not get_settings().enabled
            or frappe.db.get_value('Customer Recovery Account',document.recovery_account,'recovery_status')!='Active'):
        return {'manual':False,'queue':False,'cancel':False,'acknowledge':False}
    account,settings=authorize_account(document.recovery_account)
    configuration=get_policy(account.company)
    enabled=bool(configuration and configuration.enabled)
    return dict(manual=enabled and document.event_type=='Manual' and document.status in ('Draft','Initiated'),
        queue=enabled and bool(configuration.enable_external_delivery) and configuration.provider!='Disabled'
            and document.event_type=='Manual' and document.status=='Draft',
        cancel=document.status in ('Draft','Initiated','Queued'),
        acknowledge=enabled and document.status=='Initiated')
