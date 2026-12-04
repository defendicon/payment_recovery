"""Loopback native report/API/export scopes; guarded synthetic site, no external sends."""
import json
import unittest

import frappe
import requests
from payment_recovery.tests.integration_forecasting import guard
from payment_recovery.tests import http_forecasting as http_base
BASE = http_base.BASE


class AnalyticsHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        http_base.ForecastHTTPTests.setUpClass()
        cls.fixture = http_base.ForecastHTTPTests.fixture
        cls.tokens, cls.users = http_base.ForecastHTTPTests.tokens, http_base.ForecastHTTPTests.users
        cls.helper = http_base.ForecastHTTPTests()

    @classmethod
    def tearDownClass(cls):
        frappe.db.rollback()
        frappe.destroy()

    def request(self, label, path, **kwargs):
        return self.helper.request(label, path, **kwargs)

    def report(self, label, report, filters):
        return self.request(label, '/api/method/frappe.desk.query_report.run', params=dict(
            report_name=report, filters=json.dumps(filters), ignore_prepared_report=1,
            are_default_filters=0))

    def test_native_scoped_report_and_source_roles(self):
        customer = self.fixture['customers'][0]
        for report, filters in [('Recovery Collections', dict(customer=customer)),
                                ('Recovery Portfolio', dict(customer=customer)),
                                ('Recovery Operations', dict(dataset='commitments', customer=customer)),
                                ('Recovery Forecast Analytics', dict(dataset='targets', customer=customer))]:
            with self.subTest(report=report):
                response = self.report('full', report, filters)
                self.assertEqual(response.status_code, 200, response.text[:200])
                for label in ('none', 'disabled'):
                    self.assertIn(self.report(label, report, filters).status_code, (401, 403))
        for report in ('Recovery Collections', 'Recovery Portfolio', 'Recovery Forecast Analytics'):
            for label in ('officer', 'supervisor', 'auditor'):
                self.assertEqual(self.report(label, report, dict(customer=customer)).status_code, 403)
        for label in ('supervisor', 'auditor'):
            self.assertEqual(self.report(label, 'Recovery Operations', dict(dataset='commitments', customer=customer)).status_code, 200)

    def test_current_credit_positions_require_financial_source_roles(self):
        filters = dict(dataset='credit_positions', customer=self.fixture['customers'][0])
        response = self.report('full', 'Recovery Operations', filters)
        self.assertEqual(response.status_code, 200, response.text[:200])
        rows = response.json()['message']['result']
        self.assertEqual(len(rows), 1)
        self.assertNotIn('request_reason', rows[0])
        for label in ('officer', 'supervisor', 'auditor', 'none', 'disabled'):
            with self.subTest(label=label):
                self.assertIn(self.report(label, 'Recovery Operations', filters).status_code, (401, 403))
        self.assertEqual(self.report('partial', 'Recovery Operations',
            dict(filters, customer=self.fixture['customers'][1])).status_code, 403)

    def test_partial_customer_and_cross_company_api_filters(self):
        for endpoint, extra in [('collections.get_collections', {}), ('portfolio.get_portfolio', {}),
                                ('operations.get_operations', dict(dataset='commitments')),
                                ('forecast.get_forecast_analytics', dict(dataset='targets'))]:
            path = '/api/method/payment_recovery.analytics.' + endpoint
            for customer, status in zip(self.fixture['customers'], (200, 403)):
                response = self.request('partial', path, params=dict(extra, filters=json.dumps(dict(customer=customer))))
                self.assertEqual(response.status_code, status, endpoint)
            response = self.request('full', path, params=dict(extra, filters=json.dumps(dict(company=http_base.ForecastHTTPTests.other_company))))
            self.assertEqual(response.status_code, 403)
        self.assertEqual(self.report('partial', 'Recovery Forecast Analytics', dict(dataset='forecast_accuracy')).status_code, 403)

    def test_export_and_guest_denial_on_every_native_report(self):
        for report in ('Recovery Collections', 'Recovery Portfolio', 'Recovery Operations', 'Recovery Forecast Analytics'):
            response = self.request('full', '/api/method/frappe.desk.query_report.export_query', params=dict(
                report_name=report, file_format_type='CSV', filters='{}', export_in_background=0))
            self.assertEqual(response.status_code, 403, report)
            response = requests.get(BASE+'/api/method/frappe.desk.query_report.run', params=dict(
                report_name=report, filters='{}', ignore_prepared_report=1), timeout=20)
            self.assertIn(response.status_code, (401, 403))

    def test_user_revocation_rechecked_by_next_http_request(self):
        guard()
        user = frappe.get_doc('User', self.users['full'])
        try:
            user.enabled = 0
            user.save()
            frappe.db.commit()
            self.assertIn(self.report('full', 'Recovery Operations', dict(dataset='commitments')).status_code, (401, 403))
        finally:
            frappe.set_user('Administrator')
            user.reload()
            user.enabled = 1
            user.save()
            frappe.db.commit()


if __name__ == '__main__':
    guard()
    unittest.main(verbosity=2)
