"""Native journal/statement regression on guarded synthetic socket QA only.

Every test rolls back its native financial fixtures. Field restrictions alter only
request-local metadata and are restored; they never write Custom Fields or roles.
"""
import hashlib
import json
import unittest
from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.utils import today
from openpyxl import load_workbook

from payment_recovery.customer360 import ledger, ledger_api, ledger_export
from payment_recovery.tests.integration_forecasting import guard, setup_fixture
from payment_recovery.tests import integration_forecasting as base


class Customer360Integration(unittest.TestCase):
    receipt = base.ForecastIntegration.receipt

    @classmethod
    def setUpClass(cls):
        cls.fixture = setup_fixture()

    @classmethod
    def tearDownClass(cls):
        frappe.db.rollback()
        frappe.destroy()

    def contents(self):
        rows = {dt: frappe.db.sql(f'SELECT * FROM `tab{dt}` ORDER BY name', as_dict=True)
                for dt in ('Journal Entry', 'Journal Entry Account', 'Payment Entry',
                           'Payment Entry Reference', 'Sales Invoice', 'Sales Order',
                           'GL Entry', 'Payment Ledger Entry')}
        rows['Singles'] = frappe.db.sql('SELECT * FROM `tabSingles` ORDER BY doctype, field', as_dict=True)
        return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()

    def setUp(self):
        guard()
        frappe.set_user('Administrator')
        self.original = self.contents()
        frappe.db.savepoint('customer360_case')
        self.fixture = base.isolated_customer_fixture(type(self).fixture)
        company = self.fixture['company']
        self.customer = self.fixture['customers'][0]
        cash = frappe.db.get_value('Account', dict(company=company, account_type='Cash', is_group=0), 'name')
        center = frappe.db.get_value('Company', company, 'cost_center')
        self.journal = frappe.get_doc(dict(doctype='Journal Entry', company=company,
            posting_date=today(), voucher_type='Journal Entry',
            user_remark='SYNTHETIC final statement regression', accounts=[
                dict(account=self.fixture['receivable_account'], party_type='Customer',
                     party=self.customer, debit_in_account_currency=1000, cost_center=center),
                dict(account=cash, credit_in_account_currency=1000, cost_center=center)]))
        self.journal.insert()
        self.journal.submit()
        self.payment = self.receipt(today(), 75)
        self.baseline = self.contents()
        frappe.set_user(self.fixture['manager'])

    def tearDown(self):
        frappe.set_user('Administrator')
        frappe.db.rollback(save_point='customer360_case')
        self.assertEqual(self.contents(), self.original, 'Native fixture rollback changed old contents')

    def statement(self, **kwargs):
        return ledger_api.get_statement(customer=self.customer, company=self.fixture['company'],
            from_date=today(), to_date=today(), **kwargs)

    def test_native_named_journal_and_receipt_statement_export_and_no_writes(self):
        # Tables are intentionally absent from Frappe's scalar field list.
        self.assertNotIn('accounts', frappe.get_meta('Journal Entry').get_permitted_fieldnames())
        result = self.statement()
        self.assertEqual(result['status'], 'SUCCESS')
        self.assertEqual(result['summary']['closing_balance'], 925)
        self.assertEqual({row['voucher_no'] for row in result['records']},
                         {self.journal.name, self.payment.name})
        self.assertTrue(result['permission_coverage_verified'])
        statement = ledger_export.load_export_statement(self.customer, today(), today(),
                                                        result['statement_fingerprint'])
        workbook = load_workbook(BytesIO(ledger_export.build_excel(statement)), data_only=True)
        values = str(list(workbook.active.values))
        self.assertIn(self.journal.name, values)
        self.assertIn(self.payment.name, values)
        self.assertIn(self.journal.name, ledger_export.build_html(statement))
        self.assertEqual(self.contents(), self.baseline)

    def test_table_and_child_field_restrictions_fail_closed(self):
        parent = frappe.get_meta('Journal Entry').get_field('accounts')
        child = frappe.get_meta('Journal Entry Account').get_field('party')
        for field in (parent, child):
            with self.subTest(field=field.fieldname), patch.object(field, 'permlevel', 9):
                with self.assertRaises(frappe.PermissionError):
                    self.statement()
        self.assertEqual(self.statement()['summary']['closing_balance'], 925)
        self.assertEqual(self.contents(), self.baseline)

    def test_missing_table_and_wrong_table_type_fail_closed(self):
        field = frappe.get_meta('Journal Entry').get_field('accounts')
        with patch.object(field, 'fieldtype', 'Data'):
            with self.assertRaises(frappe.PermissionError):
                self.statement()
        self.assertFalse(ledger.table_readable('Journal Entry', 'missing_synthetic_table', {'party'}))

    def test_native_officer_customer_and_company_scope_denials(self):
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):
            self.statement()
        frappe.set_user('recovery.qa.http.partial@example.invalid')
        self.assertTrue(frappe.db.exists('User', frappe.session.user), 'Run HTTP fixture first')
        self.assertEqual(self.statement()['summary']['closing_balance'], 925)
        with self.assertRaises(frappe.PermissionError):
            ledger_api.get_statement(customer=self.fixture['customers'][1],
                company=self.fixture['company'], from_date=today(), to_date=today())
        with self.assertRaises(frappe.PermissionError):
            ledger_api.get_statement(customer=self.customer, company='Unconfigured Fictional Company')
        frappe.set_user('Guest')
        with self.assertRaises(frappe.PermissionError):
            self.statement()
        self.assertEqual(self.contents(), self.baseline)

    def test_filters_pages_fingerprint_and_native_cancellation(self):
        result = self.statement(page_size=1)
        self.assertEqual((len(result['records']), result['total']), (1, 2))
        second = self.statement(page=2, page_size=1,
            expected_fingerprint=result['statement_fingerprint'])
        self.assertNotEqual(second['records'][0]['gl_entry'], result['records'][0]['gl_entry'])
        filtered = self.statement(voucher_type='Payment Entry')
        self.assertEqual(len(filtered['records']), 1)
        self.assertEqual(filtered['summary']['closing_balance'], 925)
        frappe.set_user('Administrator')
        self.payment.cancel()
        cancelled_baseline = self.contents()
        frappe.set_user(self.fixture['manager'])
        changed = self.statement(expected_fingerprint=result['statement_fingerprint'])
        self.assertEqual(changed['status'], 'STATEMENT_CHANGED')
        self.assertEqual(changed['records'], [])
        with self.assertRaisesRegex(frappe.ValidationError, 'Statement changed'):
            ledger_export.load_export_statement(self.customer, today(), today(), result['statement_fingerprint'])
        current = self.statement()
        self.assertEqual(current['summary']['closing_balance'], 1000)
        self.assertEqual({row['voucher_no'] for row in current['records']}, {self.journal.name})
        self.assertEqual(self.contents(), cancelled_baseline)


if __name__ == '__main__':
    unittest.main(verbosity=2)
