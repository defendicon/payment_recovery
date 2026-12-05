"""Loopback selector/native-settings checks on private synthetic QA only."""
import json
import secrets
import unittest
from urllib.parse import quote

import frappe
import requests

from payment_recovery.configuration.registry import COMPANY_SETTINGS
from payment_recovery.tests.integration_forecasting import guard, setup_fixture

BASE = 'http://127.0.0.1:18091'


class ConfigurationHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard()
        cls.fixture = setup_fixture()
        cls.other = 'Recovery Configuration HTTP QA'
        if not frappe.db.exists('Company', cls.other):
            frappe.get_doc(dict(doctype='Company', company_name=cls.other,
                abbr='RCHQA', country='Pakistan', default_currency='USD')).insert()
        if not frappe.db.exists(COMPANY_SETTINGS, cls.other):
            account = frappe.db.get_value('Account', dict(company=cls.other,
                account_type='Receivable', is_group=0), 'name')
            frappe.get_doc(dict(doctype=COMPANY_SETTINGS, company=cls.other,
                receivable_account=account)).insert()
        cls.tokens = {}
        for label in ('default', 'additional', 'both', 'none', 'disabled'):
            email = 'recovery.qa.configuration.' + label + '@example.invalid'
            user = frappe.get_doc('User', email) if frappe.db.exists('User', email) else frappe.new_doc('User')
            roles = ['Accounts User'] + ([] if label == 'none' else ['Payment Recovery Administrator'])
            user.update(dict(email=email, first_name='Synthetic configuration ' + label,
                enabled=1, send_welcome_email=0, api_key=secrets.token_hex(12),
                api_secret=secrets.token_hex(24)))
            user.set('roles', [dict(role=role) for role in roles])
            user.save()
            cls.tokens[label] = f'token {user.api_key}:{user.get_password("api_secret")}'
            companies = [cls.other] if label == 'additional' else [cls.fixture['company']]
            if label == 'both':
                companies.append(cls.other)
            for company in companies:
                if not frappe.db.exists('User Permission', dict(user=email, allow='Company', for_value=company)):
                    frappe.get_doc(dict(doctype='User Permission', user=email,
                        allow='Company', for_value=company, apply_to_all_doctypes=1)).insert()
            if label == 'disabled':
                user.enabled = 0
                user.save()
        frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        frappe.db.rollback()
        frappe.destroy()

    def request(self, label, path, **kwargs):
        guard()
        headers = {'Authorization': self.tokens[label]} if label else {}
        return requests.get(BASE + path, headers=headers, timeout=20, **kwargs)

    def test_company_selector_never_discloses_unpermitted_default_or_company(self):
        endpoint = '/api/method/payment_recovery.configuration.api.get_companies'
        for label, expected in (('default', {self.fixture['company']}),
                                ('additional', {self.other}),
                                ('both', {self.fixture['company'], self.other})):
            with self.subTest(user=label):
                response = self.request(label, endpoint)
                self.assertEqual(response.status_code, 200, response.text[:250])
                result = response.json()['message']
                self.assertEqual({row['company'] for row in result['companies']}, expected)
                self.assertEqual(result['default_company'], None if label == 'additional' else self.fixture['company'])
                self.assertTrue(all(set(row) == {'company', 'currency', 'is_default'} for row in result['companies']))
                if label == 'both':
                    self.assertEqual({row['currency'] for row in result['companies']}, {'PKR', 'USD'})

    def test_native_settings_direct_and_list_company_scope(self):
        path = '/api/resource/' + quote(COMPANY_SETTINGS, safe='')
        name = '/' + quote(self.other, safe='')
        self.assertEqual(self.request('additional', path + name).status_code, 200)
        self.assertEqual(self.request('default', path + name).status_code, 403)
        response = self.request('default', path, params={
            'filters': json.dumps({'company': self.other}), 'fields': json.dumps(['name', 'company'])})
        self.assertEqual(response.status_code, 200, response.text[:250])
        self.assertEqual(response.json()['data'], [])
        response = self.request('additional', path, params={'fields': json.dumps(['name', 'company'])})
        self.assertEqual(response.status_code, 200, response.text[:250])
        self.assertEqual([row['name'] for row in response.json()['data']], [self.other])

    def test_guest_no_capability_and_disabled_authentication_denied(self):
        for label in (None, 'none', 'disabled'):
            with self.subTest(user=label):
                response = self.request(label, '/api/method/payment_recovery.configuration.api.get_companies')
                self.assertIn(response.status_code, (401, 403))


if __name__ == '__main__':
    unittest.main(verbosity=2)
