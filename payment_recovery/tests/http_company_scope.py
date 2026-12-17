"""Explicit company routing through real Frappe HTTP argument filtering.

Private synthetic socket site only. Temporary activation is restored in teardown;
no transport/deletion/financial fixtures are invoked. Tokens remain in memory.
"""
import json
import unittest
from urllib.parse import quote

import frappe

from payment_recovery.tests import http_company_configuration as configuration_http
from payment_recovery.tests import integration_company_configuration as configuration_db
from payment_recovery.configuration.registry import COMPANY_SETTINGS


class CompanyScopeHTTPTests(unittest.TestCase):
    request = configuration_http.ConfigurationHTTPTests.request
    contents = configuration_db.CompanyConfigurationIntegration.contents

    @classmethod
    def setUpClass(cls):
        configuration_http.ConfigurationHTTPTests.setUpClass.__func__(cls)
        from payment_recovery.tests.metadata import import_metadata
        for relative in ('report/recovery_consolidated_analytics/recovery_consolidated_analytics.json',
                         'page/recovery_configuration/recovery_configuration.json',
                         'sidebar/payment_recovery/payment_recovery.json'):
            import_metadata(relative)
        cls.baseline = cls.contents(cls)
        settings = frappe.get_doc(COMPANY_SETTINGS, cls.other)
        cls.flags = {field: settings.get(field) for field in ('enabled', 'enable_forecasting')}
        settings.update(dict(enabled=1, enable_forecasting=1))
        settings.save()
        cls.customer = cls.fixture['customers'][0]
        # Other synthetic race/browser suites legitimately add Customer scopes
        # to named QA users. Define this fixture's required native scope exactly
        # rather than relying on absence of any Customer User Permission rows.
        for label in ('default', 'additional', 'both'):
            user = 'recovery.qa.configuration.' + label + '@example.invalid'
            if not frappe.db.exists('User Permission', dict(user=user,
                    allow='Customer', for_value=cls.customer)):
                frappe.get_doc(dict(doctype='User Permission', user=user, allow='Customer',
                    for_value=cls.customer, apply_to_all_doctypes=1)).insert()
            frappe.clear_cache(user=user)
        key = cls.other + '::' + cls.customer
        cls.other_account = frappe.db.get_value('Customer Recovery Account', {'recovery_key': key}, 'name')
        if not cls.other_account:
            cls.other_account = frappe.get_doc(dict(doctype='Customer Recovery Account',
                recovery_key=key, company=cls.other, customer=cls.customer,
                customer_name='Synthetic shared company customer', outstanding_balance=0)).insert().name
        frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        try:
            frappe.db.rollback()
            frappe.set_user('Administrator')
            settings = frappe.get_doc(COMPANY_SETTINGS, cls.other)
            settings.update(cls.flags)
            settings.save()
            frappe.db.commit()
            assert cls.contents(cls) == cls.baseline, 'Accounting or owner settings changed'
            restored = frappe.get_doc(COMPANY_SETTINGS, cls.other)
            assert all(restored.get(field) == value for field, value in cls.flags.items())
        finally:
            frappe.destroy()

    def test_forecast_real_http_company_argument_and_unauthorized_default(self):
        path = '/api/method/payment_recovery.forecasting.api.get_forecast_configuration'
        for label, company, currency in (('additional', self.other, 'USD'),
                ('both', self.other, 'USD'), ('both', None, 'PKR'),
                ('default', None, 'PKR')):
            response = self.request(label, path, params={} if company is None else {'company': company})
            self.assertEqual(response.status_code, 200, response.text[:250])
            self.assertEqual(response.json()['message']['currency'], currency)
        for label, params in (('additional', {}), ('default', {'company': self.other}),
                              ('both', {'company': 'Unconfigured Synthetic Company'}),
                              ('none', {'company': self.other}), ('disabled', {'company': self.other}),
                              (None, {'company': self.other})):
            response = self.request(label, path, params=params)
            self.assertIn(response.status_code, (401, 403), response.text[:250])

    def test_same_customer_forecast_and_analytics_keep_company_currency(self):
        response = self.request('additional', '/api/method/payment_recovery.forecasting.api.get_forecast',
            params=dict(company=self.other, customer=self.customer, days=5))
        self.assertEqual(response.status_code, 200, response.text[:250])
        self.assertEqual(response.json()['message']['currency'], 'USD')
        response = self.request('additional', '/api/method/payment_recovery.analytics.collections.get_collections',
            params={'filters': json.dumps(dict(company=self.other, customer=self.customer))})
        self.assertEqual(response.status_code, 200, response.text[:250])
        result = response.json()['message']
        self.assertEqual((result['company'], result['currency']), (self.other, 'USD'))

    def test_simple_recovery_summary_respects_selected_company(self):
        path = '/api/method/payment_recovery.dashboard.get_account_summary'
        params = dict(recovery_account=self.other_account, company=self.other)
        self.assertEqual(self.request('default', path, params=params).status_code, 403)
        # Even with access to both companies, the default context cannot read the other account.
        self.assertEqual(self.request('both', path, params=dict(
            recovery_account=self.other_account)).status_code, 403)

    def test_native_account_same_customer_two_company_direct_and_lists(self):
        path = '/api/resource/' + quote('Customer Recovery Account', safe='')
        self.assertEqual(self.request('additional', path + '/' + quote(self.other_account, safe='')).status_code, 200)
        self.assertEqual(self.request('default', path + '/' + quote(self.other_account, safe='')).status_code, 403)
        for label, expected in (('additional', [self.other_account]), ('default', [])):
            response = self.request(label, path, params={'filters': json.dumps(dict(company=self.other,
                customer=self.customer)), 'fields': json.dumps(['name', 'company', 'customer'])})
            self.assertEqual(response.status_code, 200, response.text[:250])
            self.assertEqual([row['name'] for row in response.json()['data']], expected)

    def test_operational_http_company_arguments_and_foreign_scope_denial(self):
        endpoints = [
            ('payment_recovery.dashboard.get_dashboard', {}),
            ('payment_recovery.customer360.api.get_overview', {'customer': self.customer}),
            ('payment_recovery.credit.api.get_customer_profile', {'customer': self.customer}),
            ('payment_recovery.customer360.ledger_api.get_statement', {'customer': self.customer}),
            ('payment_recovery.customer360.aging.get_aging_summary', {'customer': self.customer}),
            ('payment_recovery.communication.center.get_center', {}),
        ]
        for endpoint, arguments in endpoints:
            with self.subTest(endpoint=endpoint):
                path = '/api/method/' + endpoint
                params = dict(arguments, company=self.other)
                response = self.request('additional', path, params=params)
                self.assertEqual(response.status_code, 200, response.text[:250])
                result = response.json()['message']
                if endpoint.endswith('get_center'):
                    self.assertEqual(result['status'], 'DISABLED')
                else:
                    self.assertEqual(result['currency'], 'USD')
                self.assertEqual(self.request('default', path, params=params).status_code, 403)

    def test_default_single_is_not_visible_to_additional_only_manager(self):
        path = '/api/resource/Payment%20Recovery%20Settings/Payment%20Recovery%20Settings'
        self.assertEqual(self.request('default', path).status_code, 200)
        self.assertEqual(self.request('additional', path).status_code, 403)

    def test_additional_only_desk_boot_hides_default_settings_without_crashing(self):
        # Desk probes Single permission for sidebar construction. A denied
        # boolean probe must not become a SessionBootFailed HTTP500.
        response = self.request('additional', '/desk/recovery-forecast-center')
        self.assertEqual(response.status_code, 200)
        self.assertIn('frappe.boot', response.text)

    def test_consolidated_native_and_api_preserve_currency_and_company_authorization(self):
        path = '/api/method/payment_recovery.analytics.consolidated.get_consolidated'
        filters = dict(companies=[self.fixture['company'], self.other], dataset='collections')
        response = self.request('both', path, params={'filters': json.dumps(filters)})
        self.assertEqual(response.status_code, 200, response.text[:250])
        result = response.json()['message']
        self.assertEqual({row['currency'] for row in result['currency_totals']}, {'USD', 'PKR'})
        self.assertNotIn('total_amount', result)
        response = self.request('additional', path)
        self.assertEqual(response.status_code, 200, response.text[:250])
        self.assertEqual([row['company'] for row in response.json()['message']['records']], [self.other])
        response = self.request('additional', '/api/method/frappe.desk.query_report.run', params=dict(
            report_name='Recovery Consolidated Analytics', filters=json.dumps(dict(companies=[self.other])),
            ignore_prepared_report=1))
        self.assertEqual(response.status_code, 200, response.text[:250])
        self.assertEqual({row['currency'] for row in response.json()['message']['result']}, {'USD'})
        for label in ('default', 'none', 'disabled', None):
            response = self.request(label, path, params={'filters': json.dumps(dict(companies=[self.other]))})
            self.assertIn(response.status_code, (401, 403))
        response = self.request('both', '/api/method/frappe.desk.query_report.export_query', params=dict(
            report_name='Recovery Consolidated Analytics', file_format_type='CSV',
            filters=json.dumps(filters), export_in_background=0))
        self.assertEqual(response.status_code, 403)


if __name__ == '__main__':
    unittest.main(verbosity=2)
