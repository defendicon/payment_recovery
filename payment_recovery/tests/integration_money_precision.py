"""Native Frappe precision compatibility; rollback-owned private socket QA only."""
import hashlib
import json
import os
import unittest
from pathlib import Path
from uuid import uuid4

import frappe

from payment_recovery.configuration.precision import require_supported_precision
from payment_recovery.recovery import get_settings
from payment_recovery.tests.integration_forecasting import ROOT, SITES_ROOT, private_redis_urls

SITE = os.environ.get('PR_QA_PRECISION_SITE', os.environ.get('PR_QA_SITE', 'recovery-fresh-phase10.invalid'))


def guard():
    # The shared QA web watchdog visits /login and populates native global caches.
    # Uncommitted metadata/cache tests require their own existing namespace.
    if not SITES_ROOT.is_relative_to(ROOT) or Path.cwd().resolve() != SITES_ROOT:
        raise RuntimeError('Private QA sites directory required')
    if Path(SITE).name != SITE or not SITE.endswith('.invalid'):
        raise RuntimeError('Private QA .invalid site name required')
    config = {}
    for path in (SITES_ROOT / 'common_site_config.json', SITES_ROOT / SITE / 'site_config.json'):
        config.update(json.loads(path.read_text()))
    if Path(config.get('db_socket', '')).resolve().parent != ROOT:
        raise RuntimeError('Private QA database socket required')
    if any(config.get(key) != url for key, url in private_redis_urls().items()):
        raise RuntimeError('Private QA Redis sockets required')
    if getattr(frappe.local, 'site', None) and frappe.local.site != SITE:
        raise RuntimeError('Unexpected initialized site')


class MoneyPrecisionIntegration(unittest.TestCase):
    financial = ('Journal Entry', 'Journal Entry Account', 'Payment Entry',
        'Payment Entry Reference', 'Sales Invoice', 'Sales Invoice Item',
        'Sales Order', 'Sales Order Item', 'Delivery Note', 'Delivery Note Item',
        'GL Entry', 'Payment Ledger Entry')

    def contents(self):
        result = {}
        for doctype in (*self.financial, 'Singles', 'Account', 'Currency', 'DefaultValue', 'Property Setter'):
            order = 'doctype, field' if doctype == 'Singles' else 'name'
            rows = frappe.db.sql(f'SELECT * FROM `tab{doctype}` ORDER BY {order}', as_dict=True)
            result[doctype] = hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()
        return result

    @classmethod
    def setUpClass(cls):
        guard()
        frappe.init(site=SITE, sites_path=str(SITES_ROOT))
        frappe.connect()
        frappe.set_user('Administrator')
        if 'payment_recovery' not in frappe.get_installed_apps():
            raise RuntimeError('Private fresh namespace must already be installed')

    @classmethod
    def tearDownClass(cls):
        frappe.db.rollback()
        frappe.clear_cache()
        frappe.destroy()

    def setUp(self):
        guard()
        frappe.set_user('Administrator')
        frappe.db.rollback()
        frappe.client_cache.clear_cache()
        self.original = self.contents()
        if not frappe.db.exists('Warehouse Type', 'Transit'):
            frappe.get_doc(dict(doctype='Warehouse Type', name='Transit')).insert()
        company = 'Recovery Precision QA ' + uuid4().hex[:8]
        frappe.get_doc(dict(doctype='Company', company_name=company,
            abbr='P'+uuid4().hex[:7], country='Pakistan', default_currency='PKR')).insert()
        receivable = frappe.db.get_value('Account', dict(company=company,
            account_type='Receivable', is_group=0), 'name')
        self.fixture = dict(company=company, receivable_account=receivable,
            customers=['Synthetic Precision Customer'])
        settings = frappe.get_single('Payment Recovery Settings')
        settings.company = company
        settings.receivable_account = receivable
        settings.save()
        self.baseline = self.contents()
        frappe.db.savepoint('precision_fixture')

    def tearDown(self):
        try:
            current = self.contents()
            for doctype in self.financial:
                self.assertEqual(current[doctype], self.baseline[doctype], doctype)
        finally:
            frappe.db.rollback()
            frappe.clear_cache()
            frappe.client_cache.clear_cache()
        self.assertEqual(self.contents(), self.original)

    def test_native_currency_precision_changes_block_before_financial_work(self):
        company = self.fixture['company']
        self.assertEqual(require_supported_precision(company), 'PKR')
        for digits in ('0', '3', '6'):
            frappe.db.set_default('currency_precision', digits)
            frappe.client_cache.delete_value('defaults::__default')
            with self.subTest(digits=digits), self.assertRaisesRegex(frappe.ValidationError, 'two-decimal'):
                get_settings()
        frappe.db.set_default('currency_precision', '2')
        frappe.client_cache.delete_value('defaults::__default')
        self.assertEqual(get_settings().company, company)

    def test_currency_format_resolves_through_native_settings(self):
        company = self.fixture['company']
        frappe.db.set_default('currency_precision', '')
        frappe.client_cache.delete_value('defaults::__default')
        frappe.db.set_single_value('System Settings', 'use_number_format_from_currency', 1)
        for number_format in ('#,###', '#,###.###'):
            frappe.db.set_value('Currency', 'PKR', 'number_format', number_format)
            frappe.clear_cache()
            frappe.client_cache.clear_cache()
            with self.subTest(number_format=number_format), self.assertRaisesRegex(frappe.ValidationError, 'two-decimal'):
                get_settings()
        # Explicit native precision takes precedence over the currency format.
        frappe.db.set_default('currency_precision', '2')
        frappe.client_cache.delete_value('defaults::__default')
        self.assertEqual(require_supported_precision(company), 'PKR')

    def test_native_custom_amount_precision_and_default_account_currency_fail_closed(self):
        from frappe.custom.doctype.property_setter.property_setter import make_property_setter
        make_property_setter('Customer Payment Commitment', 'promised_amount', 'precision', '3', 'Select')
        with self.assertRaisesRegex(frappe.ValidationError, 'two-decimal'):
            get_settings()
        frappe.db.rollback(save_point='precision_fixture')
        frappe.clear_cache()
        self.assertEqual(get_settings().company, self.fixture['company'])
        frappe.db.set_value('Account', self.fixture['receivable_account'], 'account_currency', 'USD')
        with self.assertRaisesRegex(frappe.ValidationError, 'currency configuration'):
            get_settings()

    def test_sales_off_does_not_evaluate_precision_but_active_facts_fail_closed(self):
        from payment_recovery.enforcement import engine
        frappe.db.set_default('currency_precision', '3')
        frappe.client_cache.delete_value('defaults::__default')
        self.assertEqual(str(frappe.db.get_default('currency_precision')), '3')
        doc = frappe._dict(doctype='Sales Order', docstatus=1, company=self.fixture['company'])
        self.assertIsNone(engine.active_policy(doc))
        with self.assertRaisesRegex(frappe.ValidationError, 'two-decimal'):
            engine.facts_for(self.fixture['customers'][0], doc.company, frappe._dict())


if __name__ == '__main__':
    unittest.main(verbosity=2)
