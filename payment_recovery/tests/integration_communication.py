"""Opt-in Phase 6 synthetic DB tests. No provider, email or notification sends.

Run from the guarded QA sites directory. No normal bench site is accepted.
"""
import unittest
from uuid import uuid4

import frappe
from frappe.utils import today
from payment_recovery.tests.integration_forecasting import guard, setup_fixture
from payment_recovery.communication import service


class CommunicationIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = setup_fixture()

    def setUp(self):
        frappe.set_user('Administrator')
        frappe.db.savepoint('communication_case')
        self.company = self.fixture['company']
        self.customer='Recovery QA Communication Case '+uuid4().hex
        frappe.get_doc(dict(doctype='Customer',customer_name=self.customer,customer_type='Company',
            customer_group='Recovery QA Customers',territory='All Territories')).insert()
        self.account=frappe.get_doc(dict(doctype='Customer Recovery Account',company=self.company,
            customer=self.customer,recovery_key=self.company+'::'+self.customer,
            assigned_user=self.fixture['officer'],outstanding_balance=1000)).insert().name
        for user in (self.fixture['manager'],self.fixture['officer']):
            frappe.get_doc(dict(doctype='User Permission',user=user,allow='Customer',
                for_value=self.customer,apply_to_all_doctypes=1)).insert()
        customer = frappe.get_doc('Customer',self.customer)
        customer.mobile_no = '+923001234567'
        customer.email_id = 'synthetic.customer@example.invalid'
        customer.save()
        cash = frappe.db.get_value('Account',dict(company=self.company,account_type='Cash',is_group=0),'name')
        cost_center = frappe.db.get_value('Company',self.company,'cost_center')
        journal = frappe.get_doc(dict(doctype='Journal Entry',company=self.company,posting_date=today(),
            voucher_type='Journal Entry',user_remark='SYNTHETIC communication receivable',accounts=[
                dict(account=self.fixture['receivable_account'],party_type='Customer',party=self.customer,
                    debit_in_account_currency=1000,cost_center=cost_center),
                dict(account=cash,credit_in_account_currency=1000,cost_center=cost_center)]))
        journal.insert();journal.submit()
        frappe.set_user(self.fixture['manager'])
        existing=frappe.db.get_value(service.POLICY,{'company':self.company},'name')
        self.policy = frappe.get_doc(service.POLICY,existing) if existing else frappe.new_doc(service.POLICY)
        self.policy.update(dict(company=self.company,enabled=1,provider='Mock',timezone='UTC',
            quiet_start='22:00',quiet_end='08:00',daily_limit=2,cooldown_minutes=1440,max_attempts=3,
            enable_external_delivery=0,enable_internal_tasks=0,enable_escalation=0))
        self.policy.save()
        self.template = frappe.get_doc(dict(doctype=service.TEMPLATE,company=self.company,
            title='Synthetic manual template',event_type='Manual',channel='WhatsApp',language='English',
            message_template='Dear {customer_name}, outstanding {currency} {outstanding}.')).insert()

    def tearDown(self):
        frappe.db.rollback(save_point='communication_case')
        frappe.set_user('Administrator')

    def approve(self):
        frappe.set_user('Administrator')
        result=service.approve_template(self.template.name)
        self.assertEqual(result['status'],'APPROVED')
        frappe.set_user(self.fixture['manager'])

    def contact(self,**values):
        args=dict(recovery_account=self.account,channel='WhatsApp',contact_field='mobile_no',
            consented=1,opted_out=0,reason='Synthetic explicit consent recorded')
        args.update(values)
        return service.record_contact(**args)

    def draft(self,request_id=None):
        return service.create_manual_draft(self.account,self.template.name,request_id or uuid4().hex)

    def test_01_independent_template_approval_and_edit_invalidation(self):
        with self.assertRaises(frappe.PermissionError):service.approve_template(self.template.name)
        self.approve()
        self.template.reload()
        self.assertTrue(self.template.approved)
        original=self.template.version_hash
        self.template.message_template='Updated {customer_name}'
        self.template.save()
        self.assertFalse(self.template.approved)
        self.assertNotEqual(original,self.template.version_hash)
        self.template.approved=1
        with self.assertRaises(frappe.PermissionError):self.template.save()

    def test_02_preview_and_draft_deduplication_audit_and_immutability(self):
        self.approve();contact=self.contact()
        before=frappe.db.count(service.MESSAGE,{'recovery_account':self.account})
        preview=service.preview_manual(self.account,self.template.name)
        self.assertEqual(preview['status'],'PREVIEW')
        self.assertIn('1000.00',preview['body'])
        self.assertNotIn('+923001234567',str(preview))
        self.assertEqual(frappe.db.count(service.MESSAGE,{'recovery_account':self.account}),before)
        first=self.draft('synthetic-request')
        second=self.draft('synthetic-request')
        self.assertEqual((first['status'],second['status']),('DRAFT','ALREADY_EXISTS'))
        self.assertEqual(first['message'],second['message'])
        doc=frappe.get_doc(service.MESSAGE,first['message'])
        doc.check_permission('read')
        self.assertIn(doc.name,frappe.get_list(service.MESSAGE,pluck='name'))
        self.assertEqual(frappe.db.count(service.EVENT,{'message':doc.name}),1)
        self.assertEqual(frappe.db.count(service.EVENT,{'contact_consent':contact['contact']}),1)
        doc.status='Sent'
        with self.assertRaises(frappe.PermissionError):doc.save()
        doc.flags.ignore_validate=True
        with self.assertRaises(frappe.PermissionError):doc.save(ignore_permissions=True)
        with self.assertRaises(frappe.PermissionError):doc.db_set('status','Sent')
        with self.assertRaises(frappe.PermissionError):frappe.delete_doc(service.MESSAGE,doc.name)
        from frappe.share import add
        with self.assertRaises(frappe.PermissionError):add(service.MESSAGE,doc.name,self.fixture['officer'])

    def test_03_disabled_unapproved_optout_and_unknown_contacts_fail_closed(self):
        with self.assertRaises(frappe.ValidationError):self.draft()
        self.approve()
        with self.assertRaises(frappe.ValidationError):self.draft()
        self.contact(opted_out=1)
        with self.assertRaises(frappe.ValidationError):self.draft()
        self.contact()
        self.policy.provider='Disabled';self.policy.enable_external_delivery=1
        with self.assertRaises(frappe.ValidationError):self.policy.save()
        self.policy.reload()
        self.policy.enabled=0;self.policy.save()
        with self.assertRaises(frappe.ValidationError):self.draft()
        self.policy.enabled=1;self.policy.save()
        with self.assertRaises(frappe.PermissionError):self.contact(contact_field='customer_name')
        self.assertEqual(frappe.db.count(service.MESSAGE,{'recovery_account':self.account}),0)

    def test_04_cross_account_contact_and_officer_configuration_denied(self):
        self.approve();self.contact();created=self.draft()
        frappe.set_user(self.fixture['officer'])
        # The officer has no management configuration capability.
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc(service.POLICY,self.policy.name).check_permission('read')
        with self.assertRaises(frappe.PermissionError):
            service.approve_template(self.template.name)
        doc=frappe.get_doc(service.MESSAGE,created['message'])
        # Revoke the actual synthetic assignment instead of mocking the former
        # portfolio-scan implementation of a direct account permission check.
        frappe.set_user('Administrator')
        frappe.db.set_value('Customer Recovery Account', self.account, 'assigned_user', None)
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):doc.check_permission('read')
        self.assertNotIn(doc.name, frappe.get_list(service.MESSAGE, pluck='name'))
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc(dict(doctype=service.MESSAGE,recovery_account=self.account,
                company=self.company,customer=self.customer,status='Sent')).insert(ignore_permissions=True)

    def test_05_manual_initiation_is_audited_rate_limited_and_never_sent(self):
        from unittest.mock import patch
        self.approve();self.contact()
        first=self.draft();second=self.draft()
        with patch.object(service,'frequency_reason',return_value='QUIET_HOURS'):
            self.assertEqual(service.initiate_manual(first['message'])['status'],'SUPPRESSED')
        self.assertEqual(frappe.db.get_value(service.MESSAGE,first['message'],'status'),'Draft')
        self.policy.quiet_start=None;self.policy.quiet_end=None
        self.policy.save()
        result=service.initiate_manual(first['message'])
        self.assertEqual(result['status'],'INITIATED')
        self.assertFalse(result['delivery_verified'])
        self.assertTrue(result['compose_url'].startswith('https://wa.me/923001234567?text='))
        self.assertEqual(service.initiate_manual(first['message'])['compose_url'],result['compose_url'])
        self.assertEqual(frappe.db.count(service.EVENT,{'message':first['message']}),2)
        self.assertEqual(service.initiate_manual(second['message'])['reason'],'COOLDOWN')
        self.assertEqual(service.acknowledge_manual(first['message'],'Synthetic customer response recorded')['status'],
                         'ACKNOWLEDGED')
        self.assertEqual(service.acknowledge_manual(first['message'],'Synthetic duplicate response')['status'],
                         'ALREADY_ACKNOWLEDGED')
        self.assertEqual(frappe.db.count(service.EVENT,{'message':first['message']}),3)

    def test_06_stale_draft_cannot_contact_changed_number_optout_or_template(self):
        self.approve();self.contact();created=self.draft()
        frappe.set_user('Administrator')
        customer=frappe.get_doc('Customer',self.customer)
        contact=frappe.get_doc('Contact',customer.customer_primary_contact)
        for phone in contact.phone_nos:
            if phone.is_primary_mobile_no:
                phone.phone='+923001234568'
        contact.save()
        self.assertEqual(contact.mobile_no,'+923001234568')
        frappe.set_user(self.fixture['manager'])
        with self.assertRaises(frappe.ValidationError):service.initiate_manual(created['message'])
        self.contact()
        with self.assertRaises(frappe.ValidationError):service.initiate_manual(created['message'])
        created=self.draft()
        self.contact(opted_out=1)
        with self.assertRaises(frappe.ValidationError):service.initiate_manual(created['message'])
        self.contact()
        self.template.reload();self.template.message_template='Changed {customer_name}';self.template.save()
        with self.assertRaises(frappe.ValidationError):service.initiate_manual(created['message'])

    def escalation_rule(self,**values):
        doc=dict(doctype='Recovery Escalation Rule',company=self.company,title='Synthetic inactivity rule',
            disabled=0,event_type='Inactivity',min_age_days=0,min_outstanding=100,
            min_missed_promises=0,inaction_days=0,due_within_days=3,priority='Any',
            risk_severity='Any',escalation_owner=self.fixture['manager'],sla_hours=24,reminder_hours=24)
        doc.update(values)
        return frappe.get_doc(doc).insert()

    def test_07_independent_escalation_deduplication_lifecycle_and_audit(self):
        from payment_recovery.communication import escalation as e
        rule=self.escalation_rule()
        self.assertEqual(e.preview_escalation(self.account,rule.name)['status'],'DISABLED')
        self.policy.enable_escalation=1;self.policy.save()
        preview=e.preview_escalation(self.account,rule.name)
        self.assertEqual(preview['candidates'][0]['reference'],self.account)
        first=e.open_escalation(self.account,rule.name,self.account,'Synthetic supervisor review needed')
        second=e.open_escalation(self.account,rule.name,self.account,'Synthetic retry')
        self.assertEqual(first['status'],'OPEN')
        self.assertEqual(second['status'],'ALREADY_EXISTS')
        self.assertEqual(first['escalation'],second['escalation'])
        name=first['escalation']
        for action,status in [('Acknowledge','ACKNOWLEDGED'),('Resolve','RESOLVED'),('Reopen','OPEN')]:
            self.assertEqual(e.review_escalation(name,action,'Synthetic reviewed action')['status'],status)
        self.assertEqual(frappe.db.count(e.EVENT,{'escalation':name}),4)
        event=frappe.get_doc(e.EVENT,frappe.db.get_value(e.EVENT,{'escalation':name},'name'))
        with self.assertRaises(frappe.PermissionError):event.save(ignore_permissions=True)
        self.assertEqual(frappe.db.count(service.MESSAGE,{'recovery_account':self.account}),0)

    def test_08_escalation_uses_real_balance_and_source_conditions(self):
        from payment_recovery.communication import escalation as e
        self.policy.enable_escalation=1;self.policy.save()
        expensive=self.escalation_rule(min_outstanding=1001)
        self.assertEqual(e.preview_escalation(self.account,expensive.name)['candidates'],[])
        with self.assertRaises(frappe.ValidationError):
            e.open_escalation(self.account,expensive.name,self.account,'Synthetic ineligible escalation')
        due=self.escalation_rule(event_type='Due Promise')
        self.assertEqual(e.preview_escalation(self.account,due.name)['candidates'],[])
        with self.assertRaises(frappe.ValidationError):
            e.open_escalation(self.account,due.name,'guessed-promise','Synthetic guessed reference')
        self.assertEqual(frappe.db.count(e.ESCALATION,{'recovery_account':self.account}),0)

    def test_09_promise_dates_and_real_followup_priority_conditions(self):
        from unittest.mock import patch
        from frappe.utils import add_days
        from payment_recovery.commitments import service as commitments
        from payment_recovery.communication import escalation as e
        from payment_recovery.recovery import get_settings
        settings=get_settings()
        settings.update(dict(enable_advanced_commitments=1,enable_payment_matching=0))
        settings.save()  # Owned by this case's rollback, including on a fresh site.
        request=commitments.validate_request('Synthetic communication event promise',
            'GENERAL_RECOVERY',200,today())
        name=commitments.create_commitment(self.account,request)['commitment']
        account=frappe.get_doc('Customer Recovery Account',self.account)
        settings=get_settings()
        due=self.escalation_rule(event_type='Due Promise')
        self.assertEqual([r['reference'] for r in e.candidates(account,settings,due)],[name])
        upcoming=self.escalation_rule(event_type='Upcoming Promise')
        with patch.object(e,'today',return_value=add_days(today(),-1)):
            self.assertEqual([r['reference'] for r in e.candidates(account,settings,upcoming)],[name])
        broken=self.escalation_rule(event_type='Broken Promise',min_missed_promises=1)
        installment=self.escalation_rule(event_type='Installment Missed')
        with patch.object(e,'today',return_value=add_days(today(),1)):
            self.assertEqual([r['reference'] for r in e.candidates(account,settings,broken)],[name])
            self.assertEqual(e.candidates(account,settings,installment),[])
        frappe.set_user('Administrator')  # Fixture-only native account setup, rolled back.
        account.priority='High';account.next_followup_date=add_days(today(),-2);account.save()
        frappe.set_user(self.fixture['manager'])
        priority=self.escalation_rule(event_type='High Priority')
        followup=self.escalation_rule(event_type='Overdue Follow-up',min_age_days=2)
        self.assertEqual(e.candidates(account,settings,priority)[0]['reference'],account.name)
        self.assertEqual(e.candidates(account,settings,followup)[0]['age_days'],2)
        followup.min_age_days=3;followup.save()
        self.assertEqual(e.candidates(account,settings,followup),[])

    def test_10_real_approved_recurring_installment_source(self):
        from unittest.mock import patch
        from frappe.utils import add_days
        from payment_recovery.commitments import agreements,generation
        from payment_recovery.communication import escalation as e
        from payment_recovery.recovery import get_settings
        settings=get_settings();settings.update(dict(enable_advanced_commitments=1,
            enable_multiple_commitments=1,enable_recurring_commitments=1,enable_installment_generation=1))
        settings.save()
        configuration=dict(agreement_title='Synthetic communication recurring source',
            agreement_model='Fixed Outstanding',installment_amount=100,agreement_amount=100,
            start_date=today(),end_date=today(),frequency='Daily',interval=1,purpose_code='GENERAL_RECOVERY')
        preview=agreements.preview_agreement(self.account,configuration)
        result=agreements.create_agreement(self.account,configuration,preview['schedule_fingerprint'])
        frappe.set_user('Administrator')
        for action in ('Approve','Activate'):
            agreements.transition_agreement(result['agreement'],action,result['schedule_fingerprint'],
                'Synthetic independent recurring source review')
        frappe.set_user(self.fixture['manager'])
        generated=generation.generate_installments(result['agreement'])
        self.assertEqual(generated['created_count'],1)
        account=frappe.get_doc('Customer Recovery Account',self.account)
        rule=self.escalation_rule(event_type='Installment Due')
        rows=e.candidates(account,settings,rule)
        self.assertEqual(len(rows),1)
        self.assertEqual(frappe.db.get_value('Customer Payment Commitment',rows[0]['reference'],'commitment_type'),
            'Recurring Installment')
        missed=self.escalation_rule(event_type='Installment Missed')
        with patch.object(e,'today',return_value=add_days(today(),1)):
            self.assertEqual(e.candidates(account,settings,missed)[0]['reference'],rows[0]['reference'])

    def test_11_real_risk_register_threshold_age_and_resolution(self):
        from frappe.utils import add_to_date,now_datetime
        from payment_recovery.communication import escalation as e
        from payment_recovery.credit import register
        from payment_recovery.recovery import get_settings
        frappe.set_user('Administrator')
        key=register.make_risk_key(self.company,self.customer,'SYNTHETIC_COMMUNICATION')
        register.apply_action(dict(action='CREATE',values=dict(risk_key=key,company=self.company,
            customer=self.customer,risk_code='SYNTHETIC_COMMUNICATION',severity='High',
            assigned_user=self.fixture['officer'],risk_message='Synthetic source condition')),
            add_to_date(now_datetime(),days=-3))
        name=frappe.db.get_value('Credit Risk Register',{'risk_key':key},'name')
        frappe.set_user(self.fixture['manager'])
        rule=self.escalation_rule(event_type='Risk Threshold',risk_severity='High',min_age_days=3)
        account=frappe.get_doc('Customer Recovery Account',self.account);settings=get_settings()
        self.assertEqual(e.candidates(account,settings,rule)[0]['reference'],name)
        rule.risk_severity='Critical';rule.save()
        self.assertEqual(e.candidates(account,settings,rule),[])
        rule.risk_severity='High';rule.save()
        frappe.set_user('Administrator')
        register.apply_action(dict(action='RESOLVE',name=name,risk_key=key),now_datetime())
        frappe.set_user(self.fixture['manager'])
        self.assertEqual(e.candidates(account,settings,rule),[])


if __name__=='__main__':
    guard()
    unittest.main(verbosity=2)
