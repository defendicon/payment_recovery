"""Configuration and service-owned communication document controllers."""
from contextvars import ContextVar
from datetime import datetime, timezone
from hashlib import sha256
import json

import frappe
from frappe.model.document import Document
from payment_recovery.communication.access import company_allowed, deny
from payment_recovery.communication.policy import (
    CHANNELS, EVENTS, LANGUAGES, STATES, normalize_destination, quiet_now, validate_template,
)
from payment_recovery.forecasting.settings import _integer

AUTHORIZED = ContextVar('authorized_recovery_communication_document', default=None)


class CommunicationPolicy(Document):
    def before_validate(self):
        self.validate()

    def before_change(self):
        frappe.throw('Save communication policy through document validation.', frappe.PermissionError)

    def validate(self):
        if not company_allowed(self.company, frappe.session.user, manage=True):
            deny()
        for field in ('enabled','enable_external_delivery','enable_internal_tasks','enable_escalation',
                      'enable_event_automation'):
            _integer(self.get(field) or 0, field, 0, 1)
        for field, low, high in (('daily_limit',1,100),('cooldown_minutes',0,525600),
                                ('max_attempts',1,10)):
            _integer(self.get(field), field, low, high)
        try:
            quiet_now(datetime.now(timezone.utc), self.timezone,
                      self.quiet_start or None, self.quiet_end or None)
        except ValueError as exc:
            frappe.throw(str(exc))
        # Live delivery adapters are introduced only through reviewed code.
        if self.provider not in ('Disabled','Mock'):
            frappe.throw('Unsupported communication provider.')
        if self.enable_external_delivery and self.provider == 'Disabled':
            frappe.throw('Configure an approved provider before enabling external delivery.')
        if self.provider == 'Mock' and not frappe.local.site.endswith('.invalid'):
            frappe.throw('Mock provider is restricted to isolated synthetic sites.')


class CommunicationTemplate(Document):
    def before_validate(self):
        self.validate()

    def before_change(self):
        frappe.throw('Save templates through document validation.', frappe.PermissionError)

    def validate(self):
        if not company_allowed(self.company, frappe.session.user, manage=True):
            deny()
        if self.event_type not in EVENTS or self.channel not in CHANNELS or self.language not in LANGUAGES:
            frappe.throw('Invalid template event, channel or language.')
        try:
            validate_template(self.message_template)
        except ValueError as exc:
            frappe.throw(str(exc))
        fingerprint = sha256(json.dumps([self.company, self.event_type, self.channel,
            self.language, self.message_template], ensure_ascii=False, separators=(',',':')).encode()).hexdigest()
        old = self.get_doc_before_save()
        if AUTHORIZED.get() is not self and old and self.approved and (
            self.approved_by != old.approved_by or self.approved_on != old.approved_on
        ):
            frappe.throw('Use the template approval service.', frappe.PermissionError)
        approval_change = bool(self.approved and (not old or not old.approved))
        if approval_change and AUTHORIZED.get() is not self:
            frappe.throw('Use the template approval service.', frappe.PermissionError)
        if not old or old.version_hash != fingerprint:
            self.content_author = frappe.session.user
            self.approved = 0
            self.approved_by = None
            self.approved_on = None
        elif old:
            self.content_author = old.content_author or old.modified_by or old.owner
        self.version_hash = fingerprint


class ServiceDocument(Document):
    def before_insert(self):
        self.validate()

    def before_validate(self):
        self.validate()

    def validate(self):
        if AUTHORIZED.get() is not self:
            frappe.throw('Use the authorized communication service.', frappe.PermissionError)
        account = frappe.db.get_value('Customer Recovery Account', self.recovery_account,
            ['company','customer'], as_dict=True)
        if not account or account.company != self.company or account.customer != self.customer:
            frappe.throw('Communication account scope mismatch.')
        if self.doctype == 'Recovery Contact Consent':
            try:
                normalize_destination(self.channel, self.get_password('destination'))
            except ValueError as exc:
                frappe.throw(str(exc))
        if self.doctype == 'Recovery Communication Message' and self.status not in STATES:
            frappe.throw('Invalid communication state.')
        if self.doctype == 'Recovery Escalation' and self.status not in ('Open','Acknowledged','Resolved'):
            frappe.throw('Invalid escalation state.')
        if self.doctype in ('Recovery Communication Event','Recovery Escalation Event','Recovery Webhook Receipt') and not self.is_new():
            frappe.throw('Communication events are append-only.', frappe.PermissionError)

    def before_change(self):
        frappe.throw('Communication records require authorized services.', frappe.PermissionError)

    def on_trash(self):
        frappe.throw('Communication records cannot be deleted.', frappe.PermissionError)


class EscalationRule(Document):
    def before_validate(self):
        self.validate()

    def before_change(self):
        frappe.throw('Save escalation rules through validation.',frappe.PermissionError)

    def validate(self):
        from payment_recovery.security.policies import can
        from payment_recovery.communication.escalation import ESCALATION_EVENTS
        from payment_recovery.commitments.service import money
        if not company_allowed(self.company,frappe.session.user,manage=True):
            deny()
        if self.event_type not in ESCALATION_EVENTS:
            frappe.throw('Invalid escalation event.')
        for field,low,high in (('min_age_days',0,3650),('min_missed_promises',0,1000),
                              ('inaction_days',0,3650),('due_within_days',0,90),
                              ('sla_hours',1,720),('reminder_hours',1,720),('disabled',0,1)):
            _integer(self.get(field),field,low,high)
        if money(self.min_outstanding or 0)<0:
            frappe.throw('Minimum outstanding cannot be negative.')
        if self.priority not in ('Any','Low','Normal','High','Critical'):
            frappe.throw('Invalid escalation priority.')
        if self.risk_severity not in ('Any','Review','Warning','High','Critical'):
            frappe.throw('Invalid escalation risk threshold.')
        if not (can('record_followup',self.escalation_owner)
                and can('view_company_customers',self.escalation_owner)
                and frappe.has_permission('Company','read',doc=self.company,
                    user=self.escalation_owner,ignore_share_permissions=True)):
            frappe.throw('Choose an enabled supervisor or manager with company scope.')


class CommunicationRule(Document):
    def before_validate(self):
        self.validate()

    def before_change(self):
        frappe.throw('Save communication rules through validation.',frappe.PermissionError)

    def validate(self):
        from payment_recovery.communication.escalation import ESCALATION_EVENTS
        from payment_recovery.commitments.service import money
        from payment_recovery.security.policies import can
        if not company_allowed(self.company,frappe.session.user,manage=True):
            deny()
        if self.event_type not in ESCALATION_EVENTS:
            frappe.throw('Invalid communication event.')
        for field,low,high in (('min_age_days',0,3650),('min_missed_promises',0,1000),
                              ('inaction_days',0,3650),('due_within_days',0,90),('disabled',0,1)):
            _integer(self.get(field),field,low,high)
        if money(self.min_outstanding or 0)<0:
            frappe.throw('Minimum outstanding cannot be negative.')
        if self.priority not in ('Any','Low','Normal','High','Critical'):
            frappe.throw('Invalid priority.')
        if self.risk_severity not in ('Any','Review','Warning','High','Critical'):
            frappe.throw('Invalid risk threshold.')
        template=frappe.get_doc('Recovery Communication Template',self.template)
        template.check_permission('read')
        if template.company != self.company or template.event_type != self.event_type:
            frappe.throw('Template company and event must match the rule.')
        if template.channel == 'Internal ToDo' and not can('record_followup',self.recipient):
            frappe.throw('Choose an enabled recovery recipient for internal tasks.')
