"""Native HTTP health scope/mutation/export gates; private synthetic QA only.

Retains a fictional failed customer-health row; restores the temporary designated
actor. No financial transaction or actual external notification is created.
"""
import unittest
from urllib.parse import quote
from uuid import uuid4

import frappe
from frappe.utils import now_datetime

from payment_recovery.tests import http_forecasting as auth
from payment_recovery.tests import integration_customer360 as native
from payment_recovery.credit import aging_health


class AgingHealthHTTP(unittest.TestCase):
    request = auth.ForecastHTTPTests.request
    contents = native.Customer360Integration.contents

    @classmethod
    def setUpClass(cls):
        auth.ForecastHTTPTests.setUpClass.__func__(cls)
        settings = frappe.get_single('Payment Recovery Settings')
        cls.actor = settings.default_recovery_user
        settings.default_recovery_user = cls.fixture['manager']
        settings.save()
        customer = frappe.get_doc(dict(doctype='Customer', customer_name='Synthetic health HTTP '+uuid4().hex[:10],
            customer_type='Company', customer_group='Recovery QA Customers', territory='All Territories')).insert().name
        for user in (cls.fixture['manager'], cls.users['full']):
            frappe.get_doc(dict(doctype='User Permission', user=user, allow='Customer', for_value=customer,
                apply_to_all_doctypes=1)).insert()
            frappe.clear_cache(user=user)
        frappe.set_user(cls.fixture['manager'])
        aging_health.record(cls.fixture['company'], customer, 'FAILED', now_datetime(),
                            error_type='SyntheticHTTPFailure')
        cls.name = aging_health.identity(cls.fixture['company'], customer)
        frappe.db.commit()
        cls.baseline = cls.contents(cls)

    @classmethod
    def tearDownClass(cls):
        try:
            frappe.db.rollback()
            assert cls.contents(cls) == cls.baseline, 'HTTP health checks changed financials/settings'
            frappe.set_user('Administrator')
            settings = frappe.get_single('Payment Recovery Settings')
            settings.default_recovery_user = cls.actor
            settings.save()
            frappe.db.commit()
        finally:
            frappe.destroy()

    def test_native_http_read_scope_and_mutation_denials(self):
        path = '/api/resource/'+quote(aging_health.DT, safe='')+'/'+self.name
        response = self.request('full', path)
        self.assertEqual(response.status_code, 200, response.text[:200])
        self.assertEqual(response.json()['data']['assessment_status'], 'FAILED')
        self.assertEqual(response.json()['data']['error_type'], 'SyntheticHTTPFailure')
        for actor in ('partial', 'officer', 'none', 'disabled'):
            response = self.request(actor, path)
            self.assertIn(response.status_code, (401, 403), response.text[:200])
        import requests
        self.assertIn(requests.get(auth.BASE+path, timeout=20).status_code, (401, 403))
        for method, data in [('PUT', {'assessment_status': 'VERIFIED'}), ('DELETE', None)]:
            response = self.request('full', path, method=method, json=data)
            self.assertEqual(response.status_code, 403, response.text[:200])
        response = self.request('full', '/api/resource/'+quote(aging_health.DT, safe=''),
            method='POST', json=dict(company=self.fixture['company'], assessment_status='VERIFIED'))
        self.assertEqual(response.status_code, 403, response.text[:200])
        response = self.request('full', '/api/method/frappe.client.set_value', method='POST',
            data=dict(doctype=aging_health.DT, name=self.name, fieldname='assessment_status', value='VERIFIED'))
        self.assertEqual(response.status_code, 403, response.text[:200])
        self.assertEqual(frappe.db.get_value(aging_health.DT, self.name, 'assessment_status'), 'FAILED')


if __name__ == '__main__':
    unittest.main(verbosity=2)
