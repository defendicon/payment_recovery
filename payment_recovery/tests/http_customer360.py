"""Authenticated native statement/export checks; guarded private synthetic QA."""
from io import BytesIO
import unittest

import frappe
from frappe.utils import today
from openpyxl import load_workbook

from payment_recovery.tests import http_forecasting as auth
from payment_recovery.tests import integration_customer360 as native


class Customer360HTTP(unittest.TestCase):
    request = auth.ForecastHTTPTests.request
    contents = native.Customer360Integration.contents

    @classmethod
    def setUpClass(cls):
        from payment_recovery.tests.integration_forecasting import setup_fixture
        setup_fixture()
        if not frappe.db.exists('Journal Entry', dict(
                user_remark='SYNTHETIC browser receivable fixture; no production records', docstatus=1)):
            from payment_recovery.tests.browser_fixture import main as browser_fixture
            browser_fixture()
        auth.ForecastHTTPTests.setUpClass.__func__(cls)
        cls.customer = 'Recovery QA Browser Customer'
        assert frappe.db.exists('Journal Entry', dict(
            user_remark='SYNTHETIC browser receivable fixture; no production records', docstatus=1))
        cls.posting_date = str(frappe.db.get_value('Journal Entry', dict(
            user_remark='SYNTHETIC browser receivable fixture; no production records', docstatus=1), 'posting_date'))
        cls.baseline = cls.contents(cls)

    @classmethod
    def tearDownClass(cls):
        try:
            frappe.db.rollback()
            assert cls.contents(cls) == cls.baseline, 'HTTP statement checks changed financials/settings'
        finally:
            frappe.destroy()

    def params(self, **kwargs):
        return dict(customer=self.customer, company=self.fixture['company'],
                    from_date=self.posting_date, to_date=today(), **kwargs)

    def test_named_statement_populated_journal_xlsx_and_fingerprint(self):
        path = '/api/method/payment_recovery.customer360.ledger_api.get_statement'
        response = self.request('full', path, params=self.params(voucher_type='Journal Entry'))
        self.assertEqual(response.status_code, 200, response.text[:200])
        result = response.json()['message']
        self.assertEqual(result['status'], 'SUCCESS')
        self.assertTrue(result['records'])
        self.assertTrue(all(row['voucher_type'] == 'Journal Entry' for row in result['records']))
        self.assertEqual(result['summary']['closing_balance'], 1000)
        export = '/api/method/payment_recovery.customer360.ledger_export.export_statement'
        response = self.request('full', export, params=self.params(export_format='xlsx',
            expected_fingerprint=result['statement_fingerprint']))
        self.assertEqual(response.status_code, 200, response.text[:100] if response.status_code != 200 else '')
        workbook = load_workbook(BytesIO(response.content), data_only=True)
        self.assertIn(result['records'][0]['voucher_no'], str(list(workbook.active.values)))
        from pypdf import PdfReader
        for kind in ('pdf', 'print'):
            response = self.request('full', export, params=self.params(export_format=kind,
                expected_fingerprint=result['statement_fingerprint']))
            self.assertEqual(response.status_code, 200, response.text[:200] if response.status_code != 200 else '')
            self.assertTrue(response.content.startswith(b'%PDF-'))
            document = PdfReader(BytesIO(response.content))
            self.assertTrue(document.pages)
            text = '\n'.join(page.extract_text() or '' for page in document.pages)
            self.assertIn(self.customer, text)
            self.assertIn(result['records'][0]['voucher_no'], text)
        rejected = self.request('full', export, params=self.params(export_format='xlsx', expected_fingerprint='0'*64))
        self.assertEqual(rejected.status_code, 417)

    def test_statement_export_customer_company_role_guest_disabled_denied(self):
        paths = ('/api/method/payment_recovery.customer360.ledger_api.get_statement',
                 '/api/method/payment_recovery.customer360.ledger_export.export_statement')
        for path in paths:
            params = self.params()
            if path.endswith('export_statement'):
                params.update(export_format='xlsx', expected_fingerprint='0'*64)
            for actor in ('partial', 'officer', 'none', 'disabled'):
                with self.subTest(path=path, actor=actor):
                    response = self.request(actor, path, params=params)
                    self.assertIn(response.status_code, (401, 403), response.text[:150])
            import requests
            response = requests.get(auth.BASE+path, params=params, timeout=20)
            self.assertIn(response.status_code, (401, 403))
            response = self.request('full', path, params={**params, 'company': self.other_company})
            self.assertIn(response.status_code, (401, 403))


if __name__ == '__main__':
    unittest.main(verbosity=2)
