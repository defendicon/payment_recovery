"""Committed company scheduler units on guarded synthetic infrastructure only.

Synthetic snapshots/accounts are retained. Temporary additional-company activation
is restored; full owner Single and six financial contents are hashed around jobs.
Run DB suites sequentially from private QA sites, with the bench Python.
"""
from datetime import timedelta
import unittest
from unittest.mock import patch
from uuid import uuid4

import frappe
from frappe.utils import getdate, today

from payment_recovery.configuration import jobs, registry
from payment_recovery.configuration.context import current_company
from payment_recovery.tests import integration_company_configuration as configuration


class CompanyJobIntegration(unittest.TestCase):
    contents = configuration.CompanyConfigurationIntegration.contents

    @classmethod
    def setUpClass(cls):
        cls.configuration_company = 'Recovery Scheduler USD QA'
        cls.retain_configuration = True
        configuration.CompanyConfigurationIntegration.setUpClass.__func__(cls)
        cls.baseline = cls.contents(cls)
        if not frappe.db.exists(registry.COMPANY_SETTINGS, cls.other):
            frappe.get_doc(dict(doctype=registry.COMPANY_SETTINGS, company=cls.other,
                receivable_account=cls.receivable)).insert()
        settings = frappe.get_doc(registry.COMPANY_SETTINGS, cls.other)
        cls.fields = ('enabled', 'enable_forecasting', 'enable_forecast_snapshots',
                      'enable_automatic_forecast', 'forecast_horizon',
                      'enable_advanced_commitments', 'enable_purpose_matching',
                      'enable_advanced_matching_scheduler', 'advanced_matching_scheduler_user')
        cls.original = {field: settings.get(field) for field in cls.fields}
        settings.update(dict(enabled=1, enable_forecasting=1, enable_forecast_snapshots=1,
                             enable_automatic_forecast=1, forecast_horizon=41))
        settings.save()
        cls.customer = cls.fixture['customers'][0]
        key = cls.other + '::' + cls.customer
        cls.account = frappe.db.get_value('Customer Recovery Account', {'recovery_key': key}, 'name')
        if not cls.account:
            cls.account = frappe.get_doc(dict(doctype='Customer Recovery Account',
                recovery_key=key, company=cls.other, customer=cls.customer,
                customer_name='Synthetic shared scheduler customer')).insert().name
        frappe.db.commit()
        assert cls.contents(cls) == cls.baseline

    @classmethod
    def tearDownClass(cls):
        try:
            frappe.db.rollback()
            frappe.set_user('Administrator')
            settings = frappe.get_doc(registry.COMPANY_SETTINGS, cls.other)
            settings.update(cls.original)
            settings.save()
            frappe.db.commit()
            assert cls.contents(cls) == cls.baseline, 'Financial/owner settings changed'
            assert all(frappe.get_doc(registry.COMPANY_SETTINGS, cls.other).get(f) == v
                       for f, v in cls.original.items())
        finally:
            frappe.destroy()

    def setUp(self):
        frappe.set_user('Administrator')
        frappe.db.rollback()

    def tearDown(self):
        frappe.db.rollback()
        frappe.set_user('Administrator')
        self.assertEqual(self.contents(), self.baseline)
        self.assertIsNone(current_company())

    def clock(self):
        # Retain recent observations inside the normal retention window, without
        # deleting or changing historical evidence from previous race runs.
        for _ in range(100):
            value = (getdate(today()) - timedelta(days=1 + int(uuid4().hex[:6], 16) % 330)).isoformat()
            if not frappe.db.exists('Recovery Forecast Snapshot', {'forecast_date': value}):
                return value
        self.fail('Synthetic snapshot date namespace exhausted')

    def test_two_companies_commit_deduplicate_and_keep_currency_identity(self):
        clock = self.clock()
        with patch('payment_recovery.forecasting.snapshots.today', return_value=clock), patch(
                'payment_recovery.forecasting.engine.today', return_value=clock):
            first = jobs.scheduled_forecast_cycle()
            second = jobs.scheduled_forecast_cycle()
        names = []
        for company, currency in ((self.fixture['company'], 'PKR'), (self.other, 'USD')):
            created = first['companies'][company]
            self.assertEqual(created['status'], 'CREATED', first)
            self.assertEqual(second['companies'][company]['status'], 'ALREADY_EXISTS', second)
            self.assertEqual(created['snapshot'], second['companies'][company]['snapshot'])
            doc = frappe.get_doc('Recovery Forecast Snapshot', created['snapshot'])
            self.assertEqual((doc.company, doc.currency), (company, currency))
            names.append(doc.name)
        self.assertNotEqual(*names)

    def test_one_company_failure_does_not_undo_other_company_committed_snapshot(self):
        from payment_recovery.forecasting import scheduler
        original = scheduler.create_snapshot
        def create(settings, **kwargs):
            if settings.company == self.fixture['company']:
                raise frappe.ValidationError('Synthetic isolated company failure')
            return original(settings, **kwargs)
        clock = self.clock()
        with patch.object(scheduler, 'create_snapshot', side_effect=create), patch(
                'payment_recovery.forecasting.snapshots.today', return_value=clock), patch(
                'payment_recovery.forecasting.engine.today', return_value=clock):
            result = jobs.scheduled_forecast_cycle()
        self.assertEqual(result['status'], 'PARTIAL_FAILURE', result)
        other = result['companies'][self.other]
        self.assertEqual(other['status'], 'CREATED', result)
        frappe.db.rollback()
        self.assertTrue(frappe.db.exists('Recovery Forecast Snapshot', other['snapshot']))
        self.assertEqual(result['companies'][self.fixture['company']]['error_type'], 'ValidationError')

    def test_child_job_uses_own_off_flags_and_rejects_foreign_explicit_binding(self):
        from payment_recovery.commitments.matching_scheduler import process_account
        self.assertFalse(frappe.get_doc(registry.COMPANY_SETTINGS, self.other).enable_advanced_matching_scheduler)
        self.assertEqual(process_account(self.account), {'status': 'DISABLED'})
        with self.assertRaises(frappe.PermissionError):
            process_account(self.account, company=self.fixture['company'])

    def test_enabled_named_scheduler_cannot_read_unpermitted_company(self):
        from payment_recovery.commitments.matching_scheduler import process_account
        # Named actor has only the default Company scope; identity selection must
        # never grant it access to the additional company's account.
        settings = frappe.get_doc(registry.COMPANY_SETTINGS, self.other)
        settings.update(dict(enable_advanced_commitments=1, enable_purpose_matching=1,
            enable_advanced_matching_scheduler=1,
            advanced_matching_scheduler_user=self.fixture['manager']))
        settings.save()
        with self.assertRaises(frappe.PermissionError):
            process_account(self.account, company=self.other)
        self.assertEqual(frappe.session.user, 'Administrator')
        # No commit: teardown rolls back this per-case activation.

    def test_interactive_caller_cannot_run_company_transaction_owner(self):
        frappe.set_user(self.fixture['manager'])
        with self.assertRaises(frappe.PermissionError):
            jobs.scheduled_forecast_cycle(company=self.other)


if __name__ == '__main__':
    unittest.main(verbosity=2)
