"""Real committed isolated outbox checks. No transport or production target.

Dispatch owns real commits. Fictional messages/audits remain for review. The
suite restores policy settings. It never edits accounting after fixture setup.
"""
import hashlib
import hmac
import json
import unittest
from datetime import datetime,timezone
from uuid import uuid4
from unittest.mock import patch
import frappe
from frappe.utils import now_datetime,add_to_date
from payment_recovery.tests.integration_forecasting import guard,setup_fixture
from payment_recovery.tests.browser_communication_fixture import main as browser_fixture
from payment_recovery.communication import service as s,adapters,outbox,automation,webhook


class OutboxIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        browser_fixture();cls.fixture=setup_fixture();cls.company=cls.fixture['company']
        cls.account=frappe.db.get_value('Customer Recovery Account',dict(company=cls.company,
            customer='Recovery QA Communication Browser'),'name')
        cls.config=s.get_policy(cls.company)
        fields=('enabled','enable_external_delivery','enable_internal_tasks','enable_event_automation',
                'enable_escalation','provider','quiet_start','quiet_end','daily_limit','cooldown_minutes','max_attempts')
        cls.previous={field:cls.config.get(field) for field in fields}
        cls.secret='synthetic-webhook-secret-'+uuid4().hex
        cls.previous_secret=cls.config.get_password('webhook_secret',raise_exception=False)
        cls.accounting_before=cls.accounting_checksum()

    @classmethod
    def tearDownClass(cls):
        frappe.set_user('Administrator');frappe.db.rollback();cls.config.reload()
        cls.config.update(cls.previous);cls.config.webhook_secret=cls.previous_secret or ''
        cls.config.save();frappe.db.commit()
        if cls.accounting_checksum()!=cls.accounting_before:
            raise AssertionError('Communication mutated accounting contents')

    @staticmethod
    def accounting_checksum():
        guard()
        rows={dt:frappe.db.sql(f'SELECT * FROM `tab{dt}` ORDER BY name',as_dict=True)
              for dt in ('Payment Entry','Journal Entry','Sales Invoice','Sales Order','GL Entry','Payment Ledger Entry')}
        return hashlib.sha256(json.dumps(rows,sort_keys=True,default=str).encode()).hexdigest()

    def setUp(self):
        frappe.set_user('Administrator');frappe.db.rollback();self.config.reload()
        self.config.update(dict(enabled=1,enable_external_delivery=1,enable_internal_tasks=1,
            enable_event_automation=1,enable_escalation=1,provider='Mock',quiet_start=None,quiet_end=None,
            daily_limit=100,cooldown_minutes=0,max_attempts=2,webhook_secret=self.secret))
        self.config.save();frappe.db.commit();self.created_rules=[];self.contact()

    def tearDown(self):
        frappe.set_user('Administrator');frappe.db.rollback()
        for name in self.created_rules:
            if frappe.db.exists(outbox.RULE,name):
                document=frappe.get_doc(outbox.RULE,name);document.disabled=1;document.save()
        frappe.db.commit()

    def contact(self,opted_out=0):
        frappe.set_user(self.fixture['manager'])
        s.record_contact(self.account,'WhatsApp','mobile_no',1,opted_out,'Synthetic outbox consent; no actual send')
        frappe.db.commit();frappe.set_user('Administrator')

    def template(self,event='Manual',channel='WhatsApp'):
        frappe.set_user(self.fixture['manager'])
        doc=frappe.get_doc(dict(doctype=s.TEMPLATE,company=self.company,title='Synthetic '+uuid4().hex,
            event_type=event,channel=channel,language='English',message_template='Dear {customer_name}, {outstanding}. Synthetic '+uuid4().hex)).insert()
        frappe.set_user('Administrator');s.approve_template(doc.name);frappe.db.commit();return doc.name

    def queued(self):
        name=s.create_manual_draft(self.account,self.template(),uuid4().hex)['message']
        s.queue_manual(name);frappe.db.commit();return name

    def message(self,name):return frappe.get_doc(s.MESSAGE,name)

    def test_01_committed_acceptance_is_not_delivery_and_disabled_gate(self):
        name=self.queued();self.config.enable_external_delivery=0;self.config.save();frappe.db.commit()
        with patch.object(adapters.MockProvider,'send') as send:
            self.assertEqual(outbox.dispatch_one(name)['status'],'DISABLED');send.assert_not_called()
        self.assertEqual(self.message(name).status,'Queued')
        self.config.enable_external_delivery=1;self.config.save();frappe.db.commit()
        self.assertEqual(outbox.dispatch_one(name)['status'],'SENT');frappe.db.rollback()
        message=self.message(name)
        self.assertEqual(message.status,'Sent');self.assertTrue(message.provider_reference.startswith('mock-'))
        self.assertIsNone(message.delivered_on);self.assertEqual(message.attempts,1)
        with patch.object(adapters.MockProvider,'send') as send:
            self.assertEqual(outbox.dispatch_one(name)['status'],'SENT');send.assert_not_called()
        self.assertEqual(frappe.db.count(s.EVENT,{'message':name}),4)

    def test_02_rejection_backoff_and_maximum_attempts(self):
        name=self.queued()
        with patch.object(adapters.MockProvider,'send',side_effect=adapters.Rejected()):
            self.assertEqual(outbox.dispatch_one(name)['status'],'FAILED')
        message=self.message(name)
        self.assertEqual(message.last_error_code,'PROVIDER_REJECTED');self.assertGreater(message.next_attempt_on,now_datetime())
        self.assertEqual(outbox.dispatch_one(name)['status'],'FAILED')
        message.next_attempt_on=add_to_date(now_datetime(),minutes=-1);s.save(message);frappe.db.commit()
        outbox.retry_or_recover(name)
        with patch.object(adapters.MockProvider,'send',side_effect=adapters.Rejected()):
            self.assertEqual(outbox.dispatch_one(name)['status'],'FAILED')
        message=self.message(name)
        self.assertEqual(message.last_error_code,'ATTEMPTS_EXHAUSTED');self.assertIsNone(message.next_attempt_on)
        outbox.retry_or_recover(name);self.assertEqual(self.message(name).status,'Failed')
        self.assertEqual(self.message(name).attempts,2)
        with self.assertRaises(frappe.ValidationError):s.queue_manual(name)

    def test_03_uncertain_and_abandoned_claims_never_resend(self):
        name=self.queued()
        with patch.object(adapters.MockProvider,'send',side_effect=adapters.Uncertain()):
            self.assertEqual(outbox.dispatch_one(name)['status'],'UNKNOWN')
        with patch.object(adapters.MockProvider,'send') as send:
            outbox.dispatch_one(name);send.assert_not_called()
        other=self.queued();self.assertEqual(outbox.claim(other)['status'],'CLAIMED')
        message=self.message(other);message.claimed_on=add_to_date(now_datetime(),minutes=-16)
        s.save(message);frappe.db.commit();outbox.retry_or_recover(other)
        self.assertEqual(self.message(other).status,'Unknown')
        self.assertEqual(self.message(other).last_error_code,'ABANDONED_CLAIM')

    def test_04_optout_after_queue_suppresses_transport(self):
        name=self.queued();self.contact(opted_out=1)
        with patch.object(adapters.MockProvider,'send') as send:
            self.assertEqual(outbox.dispatch_one(name)['status'],'SUPPRESSED');send.assert_not_called()
        self.assertEqual(self.message(name).attempts,0);self.contact()

    def rule(self,channel='Internal ToDo',event='Inactivity'):
        template=self.template(event,channel)
        document=frappe.get_doc(dict(doctype=outbox.RULE,company=self.company,title='Synthetic '+uuid4().hex,
            disabled=0,event_type=event,min_age_days=0,min_outstanding=100,min_missed_promises=0,
            inaction_days=0,due_within_days=3,priority='Any',risk_severity='Any',template=template,
            recipient=self.fixture['manager'] if channel=='Internal ToDo' else None)).insert()
        self.created_rules.append(document.name)
        return document

    def test_05_event_dedup_internal_task_and_stale_source(self):
        rule=self.rule();frappe.db.commit()
        self.assertEqual(automation.queue_event(self.account,rule.name)['queued'],1)
        self.assertEqual(automation.queue_event(self.account,rule.name)['queued'],0)
        name=frappe.db.get_value(s.MESSAGE,{'rule':rule.name},'name')
        with patch.object(adapters.MockProvider,'send') as send:
            result=outbox.dispatch_one(name);send.assert_not_called()
        self.assertEqual(result['status'],'SENT');task=frappe.get_doc('ToDo',result['task'])
        self.assertEqual(task.allocated_to,self.fixture['manager']);self.assertNotIn('500',task.description)
        outbox.dispatch_one(name);self.assertEqual(frappe.db.count('ToDo',{'name':task.name}),1)
        changed=self.rule('WhatsApp');frappe.db.commit()
        self.assertEqual(automation.queue_event(self.account,changed.name)['queued'],1)
        name=frappe.db.get_value(s.MESSAGE,{'rule':changed.name},'name')
        changed.disabled=1;changed.save();frappe.db.commit()
        self.assertEqual(outbox.dispatch_one(name)['status'],'SUPPRESSED')

    def callback(self,message,status,nonce=None,**changes):
        payload=dict(message=message.name,event_key=message.event_key,provider_reference=message.provider_reference,status=status)
        payload.update(changes);body=json.dumps(payload,separators=(',',':')).encode()
        stamp=str(int(datetime.now(timezone.utc).timestamp()));nonce=nonce or uuid4().hex
        signature=hmac.new(self.secret.encode(),stamp.encode()+b'.'+nonce.encode()+b'.'+body,hashlib.sha256).hexdigest()
        return dict(configuration=self.config.name,body=body,timestamp=stamp,nonce=nonce,signature=signature)

    def test_06_signed_callback_replay_and_monotonic_status(self):
        name=self.queued();outbox.dispatch_one(name);message=self.message(name);args=self.callback(message,'Delivered')
        frappe.set_user('Guest')
        self.assertEqual(webhook.apply_status(**args)['status'],'RECORDED');frappe.db.commit()
        self.assertEqual(webhook.apply_status(**args)['status'],'DUPLICATE');frappe.db.commit()
        self.assertEqual(webhook.apply_status(**self.callback(message,'Sent'))['status'],'RECORDED');frappe.db.commit()
        with self.assertRaises(frappe.PermissionError):webhook.apply_status(**{**args,'signature':'0'*64})
        frappe.db.rollback();frappe.set_user('Administrator')
        self.assertEqual(self.message(name).status,'Delivered')
        self.assertEqual(frappe.db.count(webhook.RECEIPT,{'message':name}),2)
        self.assertEqual(frappe.db.count(s.EVENT,{'message':name}),5)
        receipt=frappe.get_doc(webhook.RECEIPT,frappe.db.get_value(webhook.RECEIPT,{'message':name},'name'))
        with self.assertRaises(frappe.PermissionError):receipt.db_set('provider_status','Failed')

    def test_07_callback_rejects_draft_and_wrong_provider_reference(self):
        name=s.create_manual_draft(self.account,self.template(),uuid4().hex)['message'];frappe.db.commit()
        message=self.message(name);message.provider_reference='mock-fictional'
        with self.assertRaises(frappe.PermissionError):webhook.apply_status(**self.callback(message,'Delivered'))
        frappe.db.rollback();queued=self.queued();outbox.dispatch_one(queued)
        with self.assertRaises(frappe.PermissionError):
            webhook.apply_status(**self.callback(self.message(queued),'Delivered',provider_reference='mock-wrong'))
        frappe.db.rollback();self.assertEqual(self.message(queued).status,'Sent')

    def test_08_late_finalization_after_disable_and_early_callback(self):
        name=self.queued();claimed=outbox.claim(name)
        self.assertEqual(claimed['status'],'CLAIMED')
        self.config.enable_external_delivery=0;self.config.save();frappe.db.commit()
        self.assertEqual(outbox.finish(name,'Sent','mock-synthetic-late-'+uuid4().hex)['status'],'SENT')
        self.config.enable_external_delivery=1;self.config.save();frappe.db.commit()
        other=self.queued();claimed=outbox.claim(other)
        acceptance=claimed['provider'].send(**claimed['payload'])
        message=self.message(other);message.provider_reference=acceptance.reference
        self.assertEqual(webhook.apply_status(**self.callback(message,'Delivered'))['status'],'RECORDED')
        frappe.db.commit()
        self.assertEqual(outbox.finish(other,'Sent',acceptance.reference)['status'],'DELIVERED')
        self.assertEqual(self.message(other).status,'Delivered')

    def test_09_escalation_reminder_reuses_generic_task(self):
        from payment_recovery.communication import escalation as e
        rule=frappe.get_doc(dict(doctype=e.RULE,company=self.company,title='Synthetic reminder '+uuid4().hex,
            disabled=0,event_type='Inactivity',min_age_days=0,min_outstanding=100,min_missed_promises=0,
            inaction_days=0,due_within_days=3,priority='Any',risk_severity='Any',
            escalation_owner=self.fixture['manager'],sla_hours=24,reminder_hours=1)).insert()
        name=e.open_escalation(self.account,rule.name,self.account,'Synthetic reminder lifecycle')['escalation']
        document=frappe.get_doc(e.ESCALATION,name)
        document.next_reminder_on=add_to_date(now_datetime(),minutes=-1);s.save(document);frappe.db.commit()
        self.assertEqual(automation.remind_escalation(name)['status'],'REMINDED')
        document.reload();task=document.reminder_task
        self.assertTrue(task)
        self.assertEqual(automation.remind_escalation(name)['status'],'INELIGIBLE')
        document.next_reminder_on=add_to_date(now_datetime(),minutes=-1);s.save(document);frappe.db.commit()
        self.assertEqual(automation.remind_escalation(name)['status'],'REMINDED')
        document.reload();self.assertEqual(document.reminder_task,task)
        self.assertEqual(frappe.db.count('ToDo',{'name':task}),1)
        e.review_escalation(name,'Resolve','Synthetic reminder review complete');frappe.db.commit()
        self.assertEqual(automation.remind_escalation(name)['status'],'INELIGIBLE')
        rule.disabled=1;rule.save();frappe.db.commit()

    def test_10_latest_content_editor_cannot_approve_and_cancel_is_terminal(self):
        name=self.template();document=frappe.get_doc(s.TEMPLATE,name)
        document.message_template+=' Edited by reviewer';document.save();frappe.db.commit()
        self.assertFalse(document.approved)
        self.assertEqual(document.content_author,'Administrator')
        with self.assertRaises(frappe.PermissionError):s.approve_template(name)
        frappe.db.rollback()
        queued=self.queued()
        self.assertEqual(s.cancel_message(queued,'Synthetic cancellation')['status'],'CANCELLED');frappe.db.commit()
        with patch.object(adapters.MockProvider,'send') as send:
            self.assertEqual(outbox.dispatch_one(queued)['status'],'CANCELLED');send.assert_not_called()
        self.assertEqual(s.cancel_message(queued,'Synthetic duplicate cancellation')['status'],'ALREADY_CANCELLED')
        self.assertEqual(self.message(queued).attempts,0)

    def test_11_event_batch_advances_past_already_queued_promises(self):
        from payment_recovery.commitments import service as commitments
        from frappe.utils import today,add_days
        from payment_recovery.communication import escalation as source
        settings=frappe.get_single('Payment Recovery Settings')
        previous={field:settings.get(field) for field in ('enable_advanced_commitments','enable_multiple_commitments')}
        try:
            settings.update(dict(enable_advanced_commitments=1,enable_multiple_commitments=1));settings.save()
            due=add_days(today(),1)
            for _ in range(3660):
                if not frappe.db.exists('Customer Payment Commitment',dict(recovery_account=self.account,promised_date=due)):
                    break
                due=add_days(due,1)
            else:raise AssertionError('Synthetic batch calendar exhausted')
            for _ in range(21):
                request=commitments.validate_request('Synthetic event batch '+uuid4().hex,'GENERAL_RECOVERY','0.01',due)
                commitments.create_commitment(self.account,request)
            rule=self.rule('WhatsApp','Due Promise');frappe.db.commit()
            # Isolate these 21 source facts from retained earlier batch promises.
            with patch.object(source,'today',return_value=due):
                self.assertEqual(automation.queue_event(self.account,rule.name)['queued'],20)
                self.assertEqual(automation.queue_event(self.account,rule.name)['queued'],1)
                self.assertEqual(automation.queue_event(self.account,rule.name)['queued'],0)
            self.assertEqual(frappe.db.count(s.MESSAGE,{'rule':rule.name}),21)
        finally:
            frappe.db.rollback();settings.reload();settings.update(previous);settings.save();frappe.db.commit()

    def test_12_disabled_native_customer_after_queue_never_contacts(self):
        name=self.queued()
        customer=frappe.get_doc('Customer',self.message(name).customer)
        try:
            customer.disabled=1;customer.save();frappe.db.commit()
            with patch.object(adapters.MockProvider,'send') as send:
                self.assertEqual(outbox.dispatch_one(name)['status'],'SUPPRESSED');send.assert_not_called()
            self.assertEqual(self.message(name).attempts,0)
        finally:
            frappe.db.rollback();customer.reload();customer.disabled=0;customer.save();frappe.db.commit()


if __name__=='__main__':
    guard();unittest.main(verbosity=2)
