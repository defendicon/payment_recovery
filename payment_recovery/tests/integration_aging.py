"""Actual invoice/receipt/cancel aging and guarded risk lifecycle; private QA only."""
import unittest
from uuid import uuid4

import frappe
from frappe.utils import today, add_days

from payment_recovery.tests.integration_forecasting import guard, setup_fixture
from payment_recovery.tests.integration_customer360 import Customer360Integration as NativeContents
from payment_recovery.customer360 import aging
from payment_recovery.credit import aging_assessment, aging_register, aging_sync


class AgingIntegration(unittest.TestCase):
    contents = NativeContents.contents

    @classmethod
    def setUpClass(cls):
        cls.fixture = setup_fixture()
        # Supported native model sync, strictly behind the socket-site guard.
        guard()
        frappe.reload_doc('payment_recovery', 'doctype', 'recovery_aging_health', force=True)
        frappe.db.commit()
        frappe.clear_cache()

    @classmethod
    def tearDownClass(cls):
        frappe.db.rollback()
        frappe.destroy()

    def setUp(self):
        guard()
        frappe.set_user('Administrator')
        self.original = self.contents()
        frappe.db.savepoint('aging_native_case')
        company = self.fixture['company']
        customer = frappe.get_doc(dict(doctype='Customer', customer_name='Synthetic Aging '+uuid4().hex[:10],
            customer_type='Company', customer_group='Recovery QA Customers', territory='All Territories')).insert()
        self.customer = customer.name
        self.user = 'recovery.qa.aging.'+uuid4().hex[:10]+'@example.invalid'
        frappe.get_doc(dict(doctype='User', email=self.user, first_name='Synthetic Aging',
            enabled=1, send_welcome_email=0, roles=[dict(role=role) for role in
                ('Payment Recovery Administrator', 'Accounts User')])).insert()
        for allow, value in [('Company', company), ('Customer', customer.name)]:
            frappe.get_doc(dict(doctype='User Permission', user=self.user, allow=allow,
                for_value=value, apply_to_all_doctypes=1)).insert()
        settings = frappe.get_single('Payment Recovery Settings')
        settings.update(dict(default_recovery_user=self.user, enable_credit_automation=1,
            enable_credit_risk_register=1, enable_aging_risk=1, aging_overdue_threshold=1,
            aging_30_threshold=1, aging_60_threshold=1, aging_90_threshold=1,
            aging_credit_threshold=1))
        settings.save()
        code = 'QA-Aging-'+uuid4().hex[:10]
        frappe.get_doc(dict(doctype='Item', item_code=code, item_name=code,
            item_group='All Item Groups', stock_uom='Nos', is_stock_item=0)).insert()
        income = frappe.db.get_value('Company', company, 'default_income_account') or frappe.db.get_value(
            'Account', dict(company=company, root_type='Income', is_group=0), 'name')
        center = frappe.db.get_value('Company', company, 'cost_center')
        self.invoice = frappe.get_doc(dict(doctype='Sales Invoice', company=company,
            customer=customer.name, posting_date=add_days(today(), -5), set_posting_time=1,
            due_date=add_days(today(), -1), currency='PKR', conversion_rate=1,
            selling_price_list='Standard Selling', plc_conversion_rate=1,
            debit_to=self.fixture['receivable_account'], items=[dict(item_code=code,
            qty=1, rate=200, income_account=income, cost_center=center)]))
        self.invoice.insert()
        self.invoice.submit()
        frappe.set_user(self.user)

    def tearDown(self):
        frappe.set_user('Administrator')
        frappe.db.rollback(save_point='aging_native_case')
        self.assertEqual(self.contents(), self.original)
        frappe.clear_cache(user=self.user)

    def payment(self, amount):
        from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry
        frappe.set_user('Administrator')
        cash = frappe.db.get_value('Account', dict(company=self.fixture['company'], account_type='Cash', is_group=0), 'name')
        doc = get_payment_entry('Sales Invoice', self.invoice.name, bank_account=cash)
        doc.paid_amount = doc.received_amount = amount
        doc.reference_no = 'SYNTHETIC aging receipt'
        doc.reference_date = today()
        doc.references[0].allocated_amount = amount
        doc.insert()
        doc.submit()
        frappe.set_user(self.user)
        return doc

    def risk(self):
        return frappe.db.get_value('Credit Risk Register', dict(company=self.fixture['company'],
            customer=self.customer, risk_code='OVERDUE_RECEIVABLES'), ['name', 'risk_status', 'risk_amount'], as_dict=True)

    def test_actual_invoice_partial_receipt_cancel_and_guarded_resolution(self):
        baseline = self.contents()
        assessment = aging_assessment.assess_customer(self.customer)
        self.assertTrue(aging_sync.assessment_verified(assessment), assessment)
        self.assertEqual(assessment['summary']['net_receivable'], 200)
        result = aging_register.sync_aging_risks(dry_run=False)
        self.assertEqual(result['status'], 'SUCCESS', result)
        self.assertEqual(float(self.risk().risk_amount), 200)
        self.assertEqual(self.contents(), baseline)
        receipt = self.payment(75)
        baseline = self.contents()
        result = aging_sync.sync_scheduled_aging(dry_run=False)
        self.assertEqual(result['status'], 'SUCCESS', result)
        self.assertEqual(float(self.risk().risk_amount), 125)
        self.assertEqual(aging.get_aging_summary(self.customer)['summary']['net_receivable'], 125)
        self.assertEqual(self.contents(), baseline)
        frappe.set_user('Administrator')
        receipt.cancel()
        frappe.set_user(self.user)
        baseline = self.contents()
        aging_sync.sync_scheduled_aging(dry_run=False)
        self.assertEqual(float(self.risk().risk_amount), 200)
        self.assertEqual(self.contents(), baseline)
        self.payment(200)
        baseline = self.contents()
        aging_sync.sync_scheduled_aging(dry_run=False)
        self.assertEqual(self.risk().risk_status, 'Resolved')
        self.assertEqual(self.contents(), baseline)

    def test_unsupported_journal_does_not_resolve_existing_risk(self):
        aging_sync.sync_scheduled_aging(dry_run=False)
        risk_name = self.risk().name
        frappe.set_user('Administrator')
        cash = frappe.db.get_value('Account', dict(company=self.fixture['company'], account_type='Cash', is_group=0), 'name')
        center = frappe.db.get_value('Company', self.fixture['company'], 'cost_center')
        journal = frappe.get_doc(dict(doctype='Journal Entry', company=self.fixture['company'],
            posting_date=today(), voucher_type='Journal Entry', user_remark='SYNTHETIC unsupported aging source',
            accounts=[dict(account=self.fixture['receivable_account'], party_type='Customer',
                party=self.customer, credit_in_account_currency=200, cost_center=center),
                dict(account=cash, debit_in_account_currency=200, cost_center=center)]))
        journal.insert()
        journal.submit()
        frappe.set_user(self.user)
        baseline = self.contents()
        assessment = aging_assessment.assess_customer(self.customer)
        self.assertFalse(assessment['resolution_allowed'])
        result = aging_register.sync_aging_risks(dry_run=False)
        self.assertEqual(result['status'], 'WAITING_FOR_COVERAGE')
        self.assertEqual(frappe.db.get_value('Credit Risk Register', risk_name, 'risk_status'), 'Open')
        self.assertEqual(self.contents(), baseline)

    def test_fresh_failed_health_suppresses_amounts_without_rewriting_risk(self):
        from frappe.utils import now_datetime
        from payment_recovery.credit import aging_health, aging_reporting
        aging_sync.sync_scheduled_aging(dry_run=False)
        risk = self.risk()
        detected = frappe.db.get_value('Credit Risk Register', risk.name, 'last_detected_on')
        def summary():
            row = frappe.get_doc('Credit Risk Register', risk.name).as_dict()
            return aging_reporting.summarize_aging_records([row])
        self.assertEqual(summary()['collectible_overdue'], 200)
        overview = dict(company=self.fixture['company'], currency='PKR', customers=[], summary={}, risk_counts={})
        self.assertIn('OVERDUE_RECEIVABLES', aging_reporting.merge_alert_overview(overview)['risk_counts'])
        baseline = self.contents()
        aging_health.record(self.fixture['company'], self.customer, 'FAILED', now_datetime(),
                            error_type='SyntheticFailure')
        result = summary()
        self.assertEqual(result['collectible_overdue'], 0)
        self.assertEqual(result['unverified_conditions'], 1)
        merged = aging_reporting.merge_alert_overview(overview)
        self.assertEqual(merged['summary']['total_risk_events'], 0)
        self.assertEqual(merged['risk_counts'], {})
        self.assertEqual(merged['aging_summary']['unverified_conditions'], 1)
        self.assertEqual(result['stored_open_conditions'], 1)
        self.assertEqual(self.risk().risk_status, 'Open')
        self.assertEqual(frappe.db.get_value('Credit Risk Register', risk.name, 'last_detected_on'), detected)
        self.assertEqual(self.contents(), baseline)
        aging_sync.sync_scheduled_aging(dry_run=False)
        self.assertEqual(summary()['collectible_overdue'], 200)
        # Owner-persisted whole-stage failure suppresses every prior observation.
        aging_health.record(self.fixture['company'], None, 'FAILED', now_datetime(),
                            error_type='SyntheticStageFailure')
        self.assertEqual(summary()['collectible_overdue'], 0)

    def test_missing_health_and_native_mutation_share_scope_fail_closed(self):
        from frappe.utils import now_datetime
        from payment_recovery.credit import aging_health, aging_reporting
        row = dict(company=self.fixture['company'], customer=self.customer,
            risk_status='Open', risk_code='OVERDUE_RECEIVABLES', risk_amount=200,
            severity='High', last_detected_on=now_datetime())
        result = aging_reporting.summarize_aging_records([row])
        self.assertEqual((result['collectible_overdue'], result['unverified_conditions']), (0, 1))
        aging_sync.sync_scheduled_aging(dry_run=False)
        name = aging_health.identity(self.fixture['company'], self.customer)
        doc = frappe.get_doc(aging_health.DT, name)
        doc.check_permission('read')
        self.assertIn(name, frappe.get_list(aging_health.DT, pluck='name'))
        with self.assertRaises(frappe.PermissionError):
            doc.save()
        with self.assertRaises(frappe.PermissionError):
            doc.db_set('assessment_status', 'FAILED')
        with self.assertRaises(frappe.PermissionError):
            frappe.delete_doc(aging_health.DT, name)
        with self.assertRaises(frappe.PermissionError):
            frappe.share.add(aging_health.DT, name, self.fixture['manager'], read=1)
        frappe.set_user(self.fixture['manager'])
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc(aging_health.DT, name).check_permission('read')
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc(aging_health.DT, name).check_permission('read')
        with self.assertRaises(frappe.PermissionError):
            aging_health.record(self.fixture['company'], self.customer, 'VERIFIED', now_datetime())


if __name__ == '__main__':
    unittest.main(verbosity=2, defaultTest='AgingIntegration')
