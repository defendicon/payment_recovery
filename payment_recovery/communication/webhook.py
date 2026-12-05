"""Signed provider status updates, durable nonce replay defense, no raw payload log.

Protocol: HMAC-SHA256(secret, timestamp + '.' + nonce + '.' + raw_body).
Headers: X-Recovery-Timestamp, X-Recovery-Nonce, X-Recovery-Signature.
Body: message, event_key, provider_reference, status. Maximum 64 KiB / 300s.
The URL configuration ID binds the signature to one enabled company/provider.
"""
from datetime import datetime,timezone
from hashlib import sha256
import json

import frappe
from frappe.utils import now_datetime
from payment_recovery.communication import service as s,policy
from payment_recovery.communication.adapters import get_provider
from payment_recovery.recovery import get_settings

RECEIPT='Recovery Webhook Receipt'


def apply_status(configuration,body,timestamp,nonce,signature):
    """Caller owns transaction. Authentication precedes any body interpretation."""
    config=frappe.get_doc(s.POLICY,configuration)
    settings=get_settings(config.company)
    if (not settings.enabled or settings.company != config.company
            or not config.enabled or not config.enable_external_delivery):
        frappe.throw('Provider callback unavailable.',frappe.PermissionError)
    get_provider(config)  # Mock only on the isolated site; live providers unavailable.
    try:
        replay=policy.verify_webhook(config.get_password('webhook_secret'),body,timestamp,nonce,
                                     signature,datetime.now(timezone.utc))
        payload=json.loads(body)
        if (not isinstance(payload,dict) or set(payload)!={'message','event_key','provider_reference','status'}
                or any(not isinstance(value,str) or not value or len(value)>140 for value in payload.values())
                or payload['status'] not in ('Sent','Delivered','Failed','Acknowledged')):
            raise ValueError('Invalid provider status.')
    except (ValueError,TypeError,UnicodeError):
        frappe.throw('Invalid provider callback.',frappe.PermissionError)
    replay=sha256((config.name+'\0'+replay).encode()).hexdigest()
    digest=sha256(body).hexdigest()
    with s.atomic():
        original=frappe.get_doc(s.MESSAGE,payload['message'])
        # Trusted signed callback is a narrow internal capability. Do not elevate
        # the guest session or invoke native customer APIs under Administrator.
        account=frappe.get_doc('Customer Recovery Account',original.recovery_account,for_update=True)
        message=frappe.get_doc(s.MESSAGE,original.name,for_update=True)
        if (message.company!=config.company or account.company!=config.company
                or message.customer!=account.customer or message.channel=='Internal ToDo'
                or message.event_key!=payload['event_key']
                or message.status in ('Draft','Initiated','Queued','Cancelled','Suppressed')
                or (message.provider_reference and message.provider_reference!=payload['provider_reference'])):
            frappe.throw('Invalid provider message reference.',frappe.PermissionError)
        previous=frappe.db.get_value(RECEIPT,{'replay_key':replay},['name','body_hash'],as_dict=True)
        if previous:
            if previous.body_hash!=digest:
                frappe.throw('Provider nonce was already used.',frappe.PermissionError)
            return {'status':'DUPLICATE'}
        status=payload['status']
        # An authenticated receipt may arrive before the dispatch finalizer.
        # Sending can become Sent first; subsequent delivery still has an audit.
        if message.status=='Sending' and status in ('Delivered','Acknowledged'):
            message.provider_reference=payload['provider_reference']
            message.sent_on=now_datetime()
            s.transition(message,'Sent','Authenticated provider acceptance received.')
        if policy.transition_allowed(message.status,status):
            message.provider_reference=payload['provider_reference']
            if status=='Sent':message.sent_on=now_datetime()
            if status=='Delivered':message.delivered_on=now_datetime()
            if status=='Acknowledged':message.acknowledged_on=now_datetime()
            if status=='Failed':
                # Delivery failure after acceptance is not safe to resend.
                message.next_attempt_on=None
                message.last_error_code='PROVIDER_DELIVERY_FAILED'
            s.transition(message,status,'Authenticated provider status received.')
        s.save(frappe.get_doc(dict(doctype=RECEIPT,recovery_account=message.recovery_account,
            company=message.company,customer=message.customer,message=message.name,
            recorded_on=now_datetime(),replay_key=replay,body_hash=digest,provider_status=status)))
        return {'status':'RECORDED'}


@frappe.whitelist(allow_guest=True,methods=['POST'])
def receive():
    request=frappe.local.request
    # Frappe JSON parsing replaces form_dict rather than merging URL query
    # arguments. Read the callback's configuration binding from the URL itself.
    configuration=request.args.get('configuration')
    if not isinstance(configuration,str) or not configuration or len(configuration)>140:
        frappe.throw('Invalid provider configuration.',frappe.PermissionError)
    if request.content_length and request.content_length>65536:
        frappe.throw('Provider callback is too large.',frappe.PermissionError)
    body=request.get_data(cache=True)
    return apply_status(configuration,body,request.headers.get('X-Recovery-Timestamp'),
        request.headers.get('X-Recovery-Nonce'),request.headers.get('X-Recovery-Signature'))
