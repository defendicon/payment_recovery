"""Prior-phase follow-up/legacy matching compatibility; rollback-owned QA only."""
from contextlib import ExitStack
from datetime import datetime
from uuid import uuid4
from unittest.mock import patch
import unittest

import frappe
from frappe.utils import today, add_days

from payment_recovery.configuration.context import company_context
from payment_recovery.tests.integration_forecasting import guard, setup_fixture
from payment_recovery.tests import integration_forecasting as base
from payment_recovery.tests.integration_customer360 import Customer360Integration


class LegacyRecoveryIntegration(unittest.TestCase):
    contents = Customer360Integration.contents
    receipt = base.ForecastIntegration.receipt

    @classmethod
    def setUpClass(cls):
        cls.fixture = setup_fixture()

    @classmethod
    def tearDownClass(cls):
        frappe.db.rollback()
        frappe.destroy()

    def setUp(self):
        guard()
        frappe.set_user('Administrator')
        self.original = self.contents()
        frappe.db.savepoint('legacy_case')
        self.stack = ExitStack()
        company = 'Synthetic Legacy '+uuid4().hex[:10]
        frappe.get_doc(dict(doctype='Company', company_name=company, abbr='L'+uuid4().hex[:6],
            country='Pakistan', default_currency='PKR')).insert()
        receivable = frappe.db.get_value('Account', dict(company=company, account_type='Receivable', is_group=0), 'name')
        manager = type(self).fixture['manager']
        frappe.get_doc(dict(doctype='User Permission', user=manager, allow='Company',
            for_value=company, apply_to_all_doctypes=1)).insert()
        customer = frappe.get_doc(dict(doctype='Customer', customer_name='Synthetic Legacy '+uuid4().hex[:10],
            customer_type='Company', customer_group='Recovery QA Customers', territory='All Territories')).insert().name
        frappe.get_doc(dict(doctype='User Permission', user=manager, allow='Customer',
            for_value=customer, apply_to_all_doctypes=1)).insert()
        frappe.clear_cache(user=manager)
        frappe.get_doc(dict(doctype='Recovery Company Settings', company=company,
            receivable_account=receivable, enabled=1, enable_payment_matching=1)).insert()
        self.stack.enter_context(company_context(company))
        account = frappe.get_doc(dict(doctype='Customer Recovery Account', company=company,
            customer=customer, recovery_key=company+'::'+customer, assigned_user=manager,
            outstanding_balance=1000, recovery_status='Active')).insert().name
        self.fixture = dict(type(self).fixture, company=company, receivable_account=receivable,
                            customers=[customer], accounts=[account])
        cash = frappe.db.get_value('Account', dict(company=company, account_type='Cash', is_group=0), 'name')
        center = frappe.db.get_value('Company', company, 'cost_center')
        journal = frappe.get_doc(dict(doctype='Journal Entry', company=company,
            posting_date=add_days(today(), -3), voucher_type='Journal Entry',
            user_remark='SYNTHETIC legacy compatibility source', accounts=[
                dict(account=receivable, party_type='Customer', party=customer,
                     debit_in_account_currency=1000, cost_center=center),
                dict(account=cash, credit_in_account_currency=1000, cost_center=center)]))
        journal.insert()
        journal.submit()
        frappe.set_user(manager)

    def tearDown(self):
        self.stack.close()
        frappe.set_user('Administrator')
        frappe.db.rollback(save_point='legacy_case')
        self.assertEqual(self.contents(), self.original)
        frappe.clear_cache(user=type(self).fixture['manager'])

    def promise(self, offset=-2):
        from payment_recovery import followup
        day = add_days(today(), offset)
        with patch.object(followup, 'today', return_value=day), patch.object(
                followup, 'now_datetime', return_value=datetime.fromisoformat(day+'T12:00:00')):
            result = followup.record_followup(self.fixture['accounts'][0], 'Phone Call',
                'Promise to Pay', today(), 'Synthetic legacy promise; no notification',
                promised_amount=200, promised_date=add_days(today(), 3), company=self.fixture['company'])
        return frappe.db.get_value('Customer Payment Commitment',
            dict(recovery_account=self.fixture['accounts'][0]), 'name')

    def test_native_followup_matching_duplicate_and_cancellation_reversal(self):
        from payment_recovery import payment_matching
        from payment_recovery.recovery import get_settings
        name = self.promise()
        self.assertEqual(frappe.db.get_value('Customer Payment Commitment', name, 'commitment_type'), 'Legacy')
        payment = self.receipt(today(), 75)
        baseline = self.contents()
        settings = get_settings()
        preview = payment_matching.process_commitment(name, settings, dry_run=True)
        self.assertEqual(preview['received_amount'], 75)
        self.assertFalse(frappe.db.count('Recovery Payment Allocation', dict(commitment=name)))
        first = payment_matching.process_commitment(name, settings, dry_run=False)
        self.assertEqual((first['received_amount'], first['remaining_amount']), (75, 125))
        payment_matching.process_commitment(name, settings, dry_run=False)
        self.assertEqual(frappe.db.count('Recovery Payment Allocation', dict(commitment=name)), 1)
        self.assertEqual(self.contents(), baseline)
        frappe.set_user('Administrator')
        payment.cancel()
        frappe.set_user(self.fixture['manager'])
        baseline = self.contents()
        reversed_result = payment_matching.process_commitment(name, settings, dry_run=False)
        self.assertEqual((reversed_result['received_amount'], reversed_result['remaining_amount']), (0, 200))
        payment_matching.process_commitment(name, settings, dry_run=False)
        self.assertEqual(frappe.db.count('Recovery Payment Allocation', dict(commitment=name, allocation_status='Reversed')), 1)
        self.assertEqual(self.contents(), baseline)

    def test_same_day_receipt_requires_review_and_second_promise_is_rejected(self):
        from payment_recovery import payment_matching
        from payment_recovery.recovery import get_settings
        name = self.promise(offset=0)
        self.receipt(today(), 75)
        baseline = self.contents()
        result = payment_matching.process_commitment(name, get_settings(), dry_run=False)
        self.assertEqual(result['received_amount'], 0)
        self.assertTrue(any('Same-day' in row['reason'] for row in result['review']))
        self.assertFalse(frappe.db.count('Recovery Payment Allocation', dict(commitment=name)))
        with self.assertRaisesRegex(frappe.ValidationError, 'active payment commitment'):
            self.promise(offset=0)
        self.assertEqual(self.contents(), baseline)


if __name__ == '__main__':
    unittest.main(verbosity=2, defaultTest='LegacyRecoveryIntegration')
