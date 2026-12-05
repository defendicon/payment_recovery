"""Phase 8 native READ boundaries; guarded private synthetic site only.

Operational creation/services are separate gates. Raw read fixtures deliberately
include malformed historical bindings to prove both lists and direct reads deny
them; they are never financial entries and the whole test transaction rolls back.
"""
import unittest

import frappe

from payment_recovery.configuration.context import company_context, current_company
from payment_recovery.security.document_access import allowed_accounts
from payment_recovery.security.read_scope import ACCOUNT_SCOPE, scoped_read
from payment_recovery.tests import integration_company_configuration as configuration_tests


class CompanyScopeIntegration(unittest.TestCase):
    setUpClass = classmethod(configuration_tests.CompanyConfigurationIntegration.setUpClass.__func__)
    tearDownClass = classmethod(configuration_tests.CompanyConfigurationIntegration.tearDownClass.__func__)
    contents = configuration_tests.CompanyConfigurationIntegration.contents
    new_settings = configuration_tests.CompanyConfigurationIntegration.new_settings
    grant_other_company = configuration_tests.CompanyConfigurationIntegration.grant_other_company
    tearDown = configuration_tests.CompanyConfigurationIntegration.tearDown

    def setUp(self):
        configuration_tests.CompanyConfigurationIntegration.setUp(self)
        self.new_settings().insert()
        self.customer = self.fixture['customers'][0]
        self.other_account = frappe.get_doc(dict(doctype='Customer Recovery Account',
            recovery_key=self.other + '::' + self.customer, company=self.other,
            customer=self.customer, customer_name='Synthetic shared customer',
            assigned_user=self.fixture['officer'], outstanding_balance=900)).insert().name

    def raw(self, doctype, company=None, account=None, **values):
        doc = frappe.get_doc(dict(doctype=doctype, name=frappe.generate_hash(length=16),
            company=company or self.other, customer=self.customer,
            recovery_account=account or self.other_account, **values))
        doc.db_insert()
        return doc

    def grant(self):
        self.grant_other_company()
        frappe.set_user(self.fixture['manager'])

    def test_same_customer_two_companies_native_list_direct_and_context_memo(self):
        account = self.other_account
        default_account = self.fixture['accounts'][0]
        frappe.set_user(self.fixture['manager'])
        self.assertNotIn(account, allowed_accounts())
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc('Customer Recovery Account', account).check_permission('read')
        frappe.set_user('Administrator')
        self.grant()

        @scoped_read
        def verify():
            self.assertIn(account, allowed_accounts())
            self.assertIn(default_account, allowed_accounts())
            with company_context(self.other):
                self.assertIn(account, allowed_accounts())
                self.assertNotIn(default_account, allowed_accounts())
                listed = frappe.get_list('Customer Recovery Account', pluck='name')
                self.assertIn(account, listed)
                self.assertNotIn(default_account, listed)
                with self.assertRaises(frappe.PermissionError):
                    frappe.get_doc('Customer Recovery Account', default_account).check_permission('read')
            with company_context(self.fixture['company']):
                self.assertIn(default_account, allowed_accounts())
                self.assertNotIn(account, allowed_accounts())
            self.assertIn(account, allowed_accounts())
        verify()
        self.assertIsNone(ACCOUNT_SCOPE.get())
        self.assertIsNone(current_company())

    def test_recovery_children_and_allocations_reject_cross_company_bindings(self):
        valid = self.raw('Customer Payment Commitment')
        invalid = self.raw('Customer Payment Commitment', company=self.fixture['company'])
        allocation = self.raw('Recovery Payment Allocation', commitment=valid.name)
        bad_allocation = self.raw('Recovery Payment Allocation', commitment=invalid.name)
        self.grant()
        for doc in (valid, allocation):
            doc.check_permission('read')
            self.assertIn(doc.name, frappe.get_list(doc.doctype, pluck='name'))
        for doc in (invalid, bad_allocation):
            with self.assertRaises(frappe.PermissionError):
                doc.check_permission('read')
            self.assertNotIn(doc.name, frappe.get_list(doc.doctype, pluck='name'))

    def test_credit_reads_registered_companies_and_context_only(self):
        docs = [self.raw(dt) for dt in ('Credit Limit Request', 'Temporary Credit Request',
                                       'Credit Hold Request', 'Credit Risk Register')]
        self.grant()
        for doc in docs:
            doc.check_permission('read')
            self.assertIn(doc.name, frappe.get_list(doc.doctype, pluck='name'))
            with company_context(self.fixture['company']):
                with self.assertRaises(frappe.PermissionError):
                    doc.check_permission('read')
                self.assertNotIn(doc.name, frappe.get_list(doc.doctype, pluck='name'))

    def test_forecast_lists_require_full_scope_for_each_company(self):
        target = self.raw('Recovery Target', target_scope='Company', currency='USD')
        customer_target = self.raw('Recovery Target', target_scope='Customer', currency='USD')
        snapshot = self.raw('Recovery Forecast Snapshot', currency='USD')
        retention = self.raw('Recovery Forecast Retention Event')
        self.grant()
        for doc in (target, customer_target, snapshot, retention):
            doc.check_permission('read')
            self.assertIn(doc.name, frappe.get_list(doc.doctype, pluck='name'))
            with company_context(self.fixture['company']):
                with self.assertRaises(frappe.PermissionError):
                    doc.check_permission('read')
                self.assertNotIn(doc.name, frappe.get_list(doc.doctype, pluck='name'))

    def test_communication_lists_validate_account_and_own_company(self):
        template = self.raw('Recovery Communication Template')
        valid = self.raw('Recovery Communication Message')
        invalid = self.raw('Recovery Communication Message', company=self.fixture['company'])
        self.grant()
        for doc in (template, valid):
            doc.check_permission('read')
            self.assertIn(doc.name, frappe.get_list(doc.doctype, pluck='name'))
        with self.assertRaises(frappe.PermissionError):
            invalid.check_permission('read')
        self.assertNotIn(invalid.name, frappe.get_list(invalid.doctype, pluck='name'))
        with company_context(self.fixture['company']):
            for doc in (template, valid):
                with self.assertRaises(frappe.PermissionError):
                    doc.check_permission('read')
                self.assertNotIn(doc.name, frappe.get_list(doc.doctype, pluck='name'))

    def test_revocation_and_disabled_user_between_report_executions(self):
        self.grant()
        read = scoped_read(allowed_accounts)
        self.assertIn(self.other_account, read())
        frappe.set_user('Administrator')
        user = self.fixture['manager']
        permission = frappe.db.get_value('User Permission', dict(user=user,
            allow='Company', for_value=self.other), 'name')
        frappe.delete_doc('User Permission', permission)
        frappe.clear_cache(user=user)
        frappe.set_user(user)
        self.assertNotIn(self.other_account, read())
        frappe.set_user('Administrator')
        self.grant()
        self.assertIn(self.other_account, read())
        frappe.set_user('Administrator')
        frappe.db.set_value('User', user, 'enabled', 0)
        frappe.clear_cache(user=user)
        frappe.set_user(user)
        self.assertEqual(read(), [])

    def test_legacy_shares_fail_closed_for_recovery_and_credit(self):
        docs = [self.raw('Customer Payment Commitment'), self.raw('Credit Limit Request')]
        user = self.fixture['manager']
        for doc in docs:
            frappe.get_doc(dict(doctype='DocShare', name=frappe.generate_hash(length=16),
                share_doctype=doc.doctype, share_name=doc.name, user=user, read=1)).db_insert()
        frappe.set_user(user)
        for doc in docs:
            with self.assertRaises(frappe.PermissionError):
                doc.check_permission('read')
            with self.assertRaises(frappe.PermissionError):
                frappe.get_list(doc.doctype)

    def test_forecast_endpoints_and_native_targets_select_exact_company_settings(self):
        from frappe.utils import today
        from payment_recovery.configuration.registry import COMPANY_SETTINGS
        from payment_recovery.forecasting.api import get_forecast, get_forecast_configuration
        from payment_recovery.forecasting.snapshots import (
            save_forecast_snapshot, list_forecast_snapshots, evaluate_snapshot)
        from payment_recovery.recovery import get_settings
        # Activation remains entirely inside this guarded synthetic transaction.
        settings = frappe.get_doc(COMPANY_SETTINGS, self.other)
        settings.update(dict(enabled=1, enable_forecasting=1,
            enable_forecast_snapshots=1, enable_recovery_targets=1))
        settings.save()
        self.grant()
        self.assertEqual(get_settings().company, self.fixture['company'])
        self.assertEqual(get_forecast_configuration(company=self.other)['currency'], 'USD')
        forecast = get_forecast(customer=self.customer, days=5, company=self.other)
        self.assertEqual(forecast['currency'], 'USD')
        saved = save_forecast_snapshot(days=5, company=self.other)
        self.assertEqual(saved['status'], 'CREATED')
        self.assertEqual(save_forecast_snapshot(days=5, company=self.other)['status'], 'ALREADY_EXISTS')
        self.assertIn(saved['snapshot'], [row.name for row in list_forecast_snapshots(company=self.other)])
        self.assertNotIn(saved['snapshot'], [row.name for row in list_forecast_snapshots()])
        evaluated = evaluate_snapshot(saved['snapshot'], company=self.other)
        self.assertEqual(evaluated['currency'], 'USD')
        with self.assertRaises(frappe.PermissionError):
            evaluate_snapshot(saved['snapshot'])
        target = frappe.get_doc(dict(doctype='Recovery Target', company=self.other,
            target_scope='Customer', customer=self.customer, from_date=today(),
            to_date=today(), target_amount=123, target_status='Active')).insert()
        self.assertEqual(target.currency, 'USD')
        self.assertEqual(get_settings().company, self.fixture['company'])
        with company_context(self.fixture['company']):
            with self.assertRaises(frappe.PermissionError):
                get_forecast_configuration(company=self.other)
        with self.assertRaises(frappe.PermissionError):
            get_forecast_configuration(company='Unconfigured Synthetic Company')
        self.assertIsNone(current_company())

    def test_analytics_company_filters_keep_same_customer_and_currencies_separate(self):
        from frappe.utils import today
        from payment_recovery.analytics import collections, operations, portfolio
        from payment_recovery.configuration.registry import COMPANY_SETTINGS
        settings = frappe.get_doc(COMPANY_SETTINGS, self.other)
        settings.enabled = 1
        settings.save()
        other = self.raw('Customer Payment Commitment', commitment_currency='USD',
            promised_amount=123, remaining_amount=123, received_amount=0,
            promised_date=today(), commitment_status='Upcoming')
        self.raw('Customer Payment Commitment', company=self.fixture['company'],
            account=self.fixture['accounts'][0], commitment_currency='PKR',
            promised_amount=456, remaining_amount=456, received_amount=0,
            promised_date=today(), commitment_status='Upcoming')
        self.grant()
        filters = dict(company=self.other, customer=self.customer, from_date=today(), to_date=today())
        result = operations.run('commitments', filters)
        self.assertEqual(result['currency'], 'USD')
        self.assertEqual(result['company'], self.other)
        self.assertEqual([row['reference'] for row in result['records']], [other.name])
        self.assertEqual(result['summary']['remaining_amount'], 123)
        for run in (collections.run, portfolio.run):
            result = run(filters)
            self.assertEqual(result['currency'], 'USD')
            self.assertEqual(result['company'], self.other)
        self.assertIsNone(current_company())
        self.assertIsNone(ACCOUNT_SCOPE.get())

    def test_additional_company_balance_sync_never_stamps_default_single(self):
        from payment_recovery.configuration.registry import COMPANY_SETTINGS
        from payment_recovery.configuration.scope import authorized_company
        from payment_recovery.recovery import sync_customer_balances
        self.grant()
        with authorized_company(self.other):
            sync_customer_balances(dry_run=False)
        self.assertTrue(frappe.db.get_value(COMPANY_SETTINGS, self.other, 'last_sync'))
        self.assertEqual(self.contents(), self.baseline)

    def test_operational_api_company_arguments_use_real_receivable_and_deny_foreign_ids(self):
        from frappe.utils import today, add_days
        from payment_recovery.configuration.registry import COMPANY_SETTINGS
        from payment_recovery.commitments import api as commitments_api
        from payment_recovery.credit import api as credit_api
        from payment_recovery.customer360.api import get_overview
        from payment_recovery.communication import center, service as communication
        from payment_recovery.dashboard import get_dashboard
        try:
            settings = frappe.get_doc(COMPANY_SETTINGS, self.other)
            settings.update(dict(enabled=1, enable_advanced_commitments=1,
                enable_multiple_commitments=1))
            settings.save()
            cash = frappe.db.get_value('Account', dict(company=self.other,
                account_type='Cash', is_group=0), 'name')
            cost_center = frappe.db.get_value('Company', self.other, 'cost_center')
            journal = frappe.get_doc(dict(doctype='Journal Entry', company=self.other,
                posting_date=today(), voucher_type='Journal Entry',
                user_remark='Synthetic company-scope receivable fixture', accounts=[
                    dict(account=self.receivable, party_type='Customer', party=self.customer,
                        debit_in_account_currency=1000, cost_center=cost_center),
                    dict(account=cash, credit_in_account_currency=1000, cost_center=cost_center)]))
            journal.insert()
            journal.submit()
            template = self.raw('Recovery Communication Template', company=self.fixture['company'])
            financial_baseline = self.contents()
            self.grant()
            dashboard = get_dashboard(company=self.other)
            self.assertEqual((dashboard['company'], dashboard['currency']), (self.other, 'USD'))
            overview = get_overview(self.customer, company=self.other)
            self.assertEqual(overview['currency'], 'USD')
            profile = credit_api.get_customer_profile(self.customer, company=self.other)
            self.assertEqual(profile['company'], self.other)
            promise = commitments_api.create_commitment(self.other_account,
                'Synthetic USD company promise', 'GENERAL_RECOVERY', 123,
                add_days(today(), 2), company=self.other)
            name = promise['commitment']
            doc = frappe.get_doc('Customer Payment Commitment', name)
            self.assertEqual((doc.company, doc.customer, doc.commitment_currency),
                             (self.other, self.customer, 'USD'))
            with self.assertRaises(frappe.PermissionError):
                commitments_api.preview_commitment(self.fixture['accounts'][0],
                    'Cross company denied', 'GENERAL_RECOVERY', 50, add_days(today(), 2),
                    company=self.other)
            self.assertEqual(center.get_center(company=self.other)['status'], 'DISABLED')
            with self.assertRaises(frappe.PermissionError):
                communication.approve_template(template.name, company=self.other)
            self.assertEqual(self.contents(), financial_baseline)
        finally:
            # The test owns all synthetic financial setup; services never commit.
            frappe.db.rollback()

    def test_additional_only_manager_cannot_read_or_rebind_default_single(self):
        from payment_recovery.configuration.registry import SINGLE
        self.grant_other_company()
        user = self.fixture['manager']
        permission = frappe.db.get_value('User Permission', dict(user=user,
            allow='Company', for_value=self.fixture['company']), 'name')
        frappe.delete_doc('User Permission', permission)
        frappe.clear_cache(user=user)
        frappe.set_user(user)
        settings = frappe.get_single(SINGLE)
        with self.assertRaises(frappe.PermissionError):
            settings.check_permission('read')
        settings.company = self.other
        settings.receivable_account = self.receivable
        with self.assertRaises(frappe.PermissionError):
            settings.save(ignore_permissions=True)
        self.assertEqual(self.contents(), self.baseline)

    def test_default_single_legacy_share_cannot_restore_denied_access(self):
        from payment_recovery.configuration.registry import SINGLE
        user = self.fixture['manager']
        frappe.get_doc(dict(doctype='DocShare', name=frappe.generate_hash(length=16),
            share_doctype=SINGLE, share_name=SINGLE, user=user, read=1)).db_insert()
        frappe.set_user(user)
        with self.assertRaises(frappe.PermissionError):
            frappe.has_permission(SINGLE, 'read')
        with self.assertRaises(frappe.PermissionError):
            frappe.get_single(SINGLE).check_permission('read')


if __name__ == '__main__':
    unittest.main(verbosity=2)
