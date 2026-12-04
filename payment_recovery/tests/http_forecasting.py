"""Authenticated loopback HTTP permission checks on synthetic private QA only."""
import json
import secrets
import unittest
import uuid
from urllib.parse import quote

import frappe
import requests
from payment_recovery.tests.integration_forecasting import guard, setup_fixture

BASE = 'http://127.0.0.1:18091'


class ForecastHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard()
        cls.fixture = setup_fixture()
        cls.other_company = 'Recovery HTTP Other QA'
        if not frappe.db.exists('Company', cls.other_company):
            frappe.get_doc(dict(doctype='Company',company_name=cls.other_company,
                abbr='RHOQA',country='Pakistan',default_currency='PKR')).insert()
        cls.tokens = {}
        roles = {
            'full': ['Payment Recovery Administrator', 'Accounts User'],
            'partial': ['Payment Recovery Administrator', 'Accounts User'],
            'officer': ['Payment Recovery Officer', 'Payment Recovery Master Reader'],
            'supervisor': ['Payment Recovery Supervisor', 'Payment Recovery Master Reader'],
            'auditor': ['Payment Recovery Auditor', 'Payment Recovery Master Reader'],
            'none': ['Accounts User'],
            'disabled': ['Payment Recovery Administrator', 'Accounts User'],
        }
        cls.users = {}
        for label, user_roles in roles.items():
            email = f'recovery.qa.http.{label}@example.invalid'
            user = frappe.get_doc('User', email) if frappe.db.exists('User', email) else frappe.new_doc('User')
            user.update(dict(email=email, first_name='Synthetic HTTP '+label, enabled=1,
                send_welcome_email=0, api_key=secrets.token_hex(12), api_secret=secrets.token_hex(24)))
            user.set('roles', [dict(role=r) for r in user_roles])
            user.save()
            cls.tokens[label] = f'token {user.api_key}:{user.get_password("api_secret")}'
            cls.users[label] = email
            scope = cls.fixture['customers'][:1] if label == 'partial' else cls.fixture['scope_customers']
            for allow, value in [('Company', cls.fixture['company'])] + [('Customer', c) for c in scope]:
                if not frappe.db.exists('User Permission', dict(user=email, allow=allow, for_value=value)):
                    frappe.get_doc(dict(doctype='User Permission', user=email, allow=allow,
                        for_value=value, apply_to_all_doctypes=1)).insert()
            if label == 'disabled':
                user.enabled = 0
                user.save()
        year = 2100 + int(uuid.uuid4().hex[:4], 16) % 5000
        # Repeated QA runs retain fictional targets. Choose a genuinely unused
        # period instead of eventually colliding with a previous random fixture.
        for _attempt in range(5000):
            if not frappe.db.exists('Recovery Target', dict(company=cls.fixture['company'],
                    target_status='Active', from_date=['<=', f'{year}-06-30'],
                    to_date=['>=', f'{year}-06-01'])):
                break
            year = 2100 + (year - 2100 + 1) % 5000
        else:
            raise RuntimeError('Synthetic target period namespace exhausted')
        cls.targets = []
        for customer in cls.fixture['customers']:
            cls.targets.append(frappe.get_doc(dict(doctype='Recovery Target',
                company=cls.fixture['company'], target_scope='Customer', customer=customer,
                target_status='Active', from_date=f'{year}-06-01', to_date=f'{year}-06-30',
                target_amount=100, remarks='Synthetic HTTP scope fixture')).insert().name)
        from payment_recovery.forecasting.snapshots import create_snapshot
        cls.snapshot = create_snapshot(frappe.get_single('Payment Recovery Settings'), days=23)['snapshot']
        frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        frappe.db.rollback()
        frappe.destroy()

    def request(self, label, path, method='GET', **kwargs):
        return requests.request(method, BASE+path, headers={'Authorization':self.tokens[label],
            'Accept':'application/json'}, timeout=20, **kwargs)

    def doc(self, label, doctype, name):
        return self.request(label, '/api/resource/'+quote(doctype, safe='')+'/'+quote(name, safe=''))

    def test_full_scope_native_read_list_and_api(self):
        self.assertEqual(self.doc('full', 'Recovery Target', self.targets[0]).status_code, 200)
        self.assertEqual(self.doc('full', 'Recovery Forecast Snapshot', self.snapshot).status_code, 200)
        response = self.request('full', '/api/resource/Recovery%20Target', params={
            'fields':json.dumps(['name']), 'filters':json.dumps([['name','in',self.targets]])})
        self.assertEqual(response.status_code, 200)
        self.assertEqual({r['name'] for r in response.json()['data']}, set(self.targets))
        response = self.request('full', '/api/method/payment_recovery.forecasting.api.get_forecast', params={'days':7})
        self.assertEqual(response.status_code, 200)

    def test_partial_customer_scope_agrees_for_native_list_and_direct_read(self):
        self.assertEqual(self.doc('partial','Recovery Target',self.targets[0]).status_code, 200)
        self.assertEqual(self.doc('partial','Recovery Target',self.targets[1]).status_code, 403)
        self.assertEqual(self.doc('partial','Recovery Forecast Snapshot',self.snapshot).status_code, 403)
        response = self.request('partial', '/api/resource/Recovery%20Target', params={
            'fields':json.dumps(['name']), 'filters':json.dumps([['name','in',self.targets]])})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([r['name'] for r in response.json()['data']], self.targets[:1])
        response = self.request('partial', '/api/method/payment_recovery.forecasting.api.get_customer_forecast_panel',
            params={'customer':self.fixture['customers'][1]})
        self.assertEqual(response.status_code, 403)

    def test_roles_without_settings_capability_cannot_read_targets_or_snapshots(self):
        for label in ('officer','supervisor','auditor','none'):
            with self.subTest(role=label):
                self.assertEqual(self.doc(label,'Recovery Target',self.targets[0]).status_code,403)
                self.assertEqual(self.doc(label,'Recovery Forecast Snapshot',self.snapshot).status_code,403)
                response=self.request(label,'/api/resource/Recovery%20Target')
                self.assertEqual(response.status_code,403)

    def test_disabled_authentication_rejected(self):
        response=self.request('disabled','/api/method/frappe.auth.get_logged_user')
        self.assertIn(response.status_code,(401,403))

    def test_cross_company_reference_and_creation_denied(self):
        self.assertEqual(self.doc('full','Company',self.other_company).status_code,403)
        response=self.request('full','/api/resource/Recovery%20Target',method='POST',json={
            'company':self.other_company,'target_scope':'Company','target_status':'Active',
            'from_date':'2099-01-01','to_date':'2099-01-31','target_amount':100})
        self.assertEqual(response.status_code,403)
        response=self.doc('full','Recovery Target','SYNTHETIC-MISSING-'+uuid.uuid4().hex)
        self.assertEqual(response.status_code,404)

    def test_native_mutation_export_and_share_denied(self):
        response=self.request('partial','/api/resource/Recovery%20Target',method='POST',json={
            'company':self.fixture['company'],'target_scope':'Company','target_status':'Active',
            'from_date':'2099-01-01','to_date':'2099-01-31','target_amount':100})
        self.assertEqual(response.status_code,403)
        response=self.request('full','/api/resource/Recovery%20Forecast%20Snapshot/'+quote(self.snapshot),
            method='PUT',json={'projected_amount':999})
        self.assertEqual(response.status_code,403)
        response=self.request('full','/api/method/frappe.share.add',method='POST',data={
            'doctype':'Recovery Target','name':self.targets[0],'user':self.users['officer'],'read':1})
        self.assertEqual(response.status_code,403)
        response=self.request('full','/api/method/frappe.desk.reportview.export_query',params={
            'doctype':'Recovery Target','file_format_type':'CSV','fields':json.dumps(['name'])})
        self.assertEqual(response.status_code,403)

    def test_legacy_share_cannot_bypass_scope(self):
        # Simulate a pre-policy share through guarded fixture insertion only.
        # No production share is created, edited or removed by this program.
        guard()
        share=frappe.get_doc(dict(doctype='DocShare',share_doctype='Recovery Target',
            share_name=self.targets[1],user=self.users['partial'],read=1,share=0,write=0,everyone=0))
        share.name=frappe.generate_hash(length=10)
        share.db_insert()
        frappe.db.commit()
        try:
            self.assertEqual(self.doc('partial','Recovery Target',self.targets[1]).status_code,403)
            self.assertEqual(self.request('partial','/api/resource/Recovery%20Target').status_code,403)
        finally:
            frappe.db.delete('DocShare',{'name':share.name})
            frappe.db.commit()


if __name__ == '__main__':
    guard()
    unittest.main(verbosity=2)
