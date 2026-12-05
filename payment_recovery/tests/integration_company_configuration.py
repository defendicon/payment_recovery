"""Phase 8 native configuration foundation; private synthetic socket site only.

Operational services are intentionally not switched to multi-company yet. These
tests prove registry/validation/native access independently of later release gates.
"""
import hashlib
import json
import unittest
from uuid import uuid4

import frappe
from payment_recovery.configuration import registry
from payment_recovery.configuration.context import company_context, current_company
from payment_recovery.tests.integration_forecasting import guard, setup_fixture


class CompanyConfigurationIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = setup_fixture()
        cls.other = getattr(cls, 'configuration_company', 'Recovery Configuration USD QA')
        # Committed scheduler tests retain native settings by design. Rollback
        # configuration suites need an unregistered identity, never deletion of
        # another suite's durable configuration/history.
        if (frappe.db.exists(registry.COMPANY_SETTINGS, cls.other)
                and not getattr(cls, 'retain_configuration', False)):
            cls.other += ' ' + uuid4().hex[:8]
        if not frappe.db.exists('Company', cls.other):
            frappe.get_doc(dict(doctype='Company', company_name=cls.other,
                abbr='R' + uuid4().hex[:7], country='Pakistan', default_currency='USD')).insert()
        cls.receivable = frappe.db.get_value('Account', dict(company=cls.other,
            account_type='Receivable', is_group=0), 'name')
        assert cls.receivable
        frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        frappe.db.rollback()
        frappe.destroy()

    def setUp(self):
        guard()
        frappe.set_user('Administrator')
        frappe.db.rollback()
        self.baseline = self.contents()

    def tearDown(self):
        try:
            self.assertEqual(self.contents(), self.baseline)
        finally:
            # The test owns the whole transaction. Full rollback also works if
            # InnoDB discarded every savepoint following a conflict.
            frappe.db.rollback()
            frappe.set_user('Administrator')
            frappe.clear_cache(user=self.fixture['manager'])
        self.assertEqual(self.contents(), self.baseline)
        self.assertIsNone(current_company())

    def contents(self):
        data = {dt: frappe.db.sql(f'SELECT * FROM `tab{dt}` ORDER BY name', as_dict=True)
            for dt in ('Payment Entry', 'Journal Entry', 'Sales Invoice', 'Sales Order',
                       'GL Entry', 'Payment Ledger Entry')}
        data['owner_settings'] = frappe.db.sql(
            "SELECT * FROM tabSingles WHERE doctype='Payment Recovery Settings' ORDER BY field",
            as_dict=True)
        return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()

    def new_settings(self, **values):
        return frappe.get_doc(dict(doctype=registry.COMPANY_SETTINGS,
            company=self.other, receivable_account=self.receivable, **values))

    def grant_other_company(self):
        user = self.fixture['manager']
        if not frappe.db.exists('User Permission', dict(user=user, allow='Company', for_value=self.other)):
            frappe.get_doc(dict(doctype='User Permission', user=user, allow='Company',
                for_value=self.other, apply_to_all_doctypes=1)).insert()
        frappe.clear_cache(user=user)

    def test_default_remains_single_authority_and_additional_currency_is_exact(self):
        doc = self.new_settings().insert()
        self.assertEqual(doc.company_currency, 'USD')
        for field in doc.meta.fields:
            if field.fieldname == 'enabled' or field.fieldname.startswith('enable_'):
                self.assertFalse(doc.get(field.fieldname), field.fieldname)
        self.assertEqual(registry.read_settings().doctype, registry.SINGLE)
        self.assertEqual(registry.read_settings(self.fixture['company']).receivable_account,
                         self.fixture['receivable_account'])
        self.assertEqual(registry.read_settings(self.other).name, doc.name)
        self.assertIn(self.other, registry.configured_companies())
        self.assertEqual(self.contents(), self.baseline)

    def test_initial_single_configuration_remains_reachable_without_company_registry(self):
        from payment_recovery.configuration.api import get_companies
        try:
            frappe.db.set_single_value(registry.SINGLE, 'company', '')
            frappe.clear_document_cache(registry.SINGLE, registry.SINGLE)
            self.assertTrue(get_companies()['can_initialize_default'])
            settings = frappe.get_single(registry.SINGLE)
            settings.check_permission('write')
            settings.company = self.fixture['company']
            settings.save()
            self.assertFalse(get_companies()['can_initialize_default'])
            frappe.set_user(self.fixture['officer'])
            self.assertFalse(get_companies()['can_initialize_default'])
        finally:
            frappe.db.rollback()
            frappe.set_user('Administrator')

    def test_duplicate_default_identity_and_default_rebind_are_rejected(self):
        with self.assertRaisesRegex(frappe.ValidationError, 'default company'):
            frappe.get_doc(dict(doctype=registry.COMPANY_SETTINGS,
                company=self.fixture['company'],
                receivable_account=self.fixture['receivable_account'])).insert()
        self.new_settings().insert()
        settings = frappe.get_single(registry.SINGLE)
        settings.company = self.other
        settings.receivable_account = self.receivable
        with self.assertRaisesRegex(frappe.ValidationError, 'existing configuration source'):
            settings.save()
        self.assertEqual(registry.default_company(), self.fixture['company'])

    def test_invalid_financial_bindings_and_intervals_cannot_be_saved(self):
        for values, message in ((dict(receivable_account=self.fixture['receivable_account']), 'receivable account'),
                                (dict(minimum_balance=-1), 'thresholds'),
                                (dict(default_interval=0), 'whole number'),
                                (dict(forecast_horizon=91), 'whole number'),
                                (dict(aging_90_threshold=0), 'positive')):
            with self.subTest(values=values):
                doc = self.new_settings()
                doc.update(values)
                with self.assertRaisesRegex(frappe.ValidationError, message):
                    doc.insert()
        frappe.db.set_value('Account', self.receivable, 'account_currency', 'PKR')
        with self.assertRaisesRegex(frappe.ValidationError, 'company currency'):
            self.new_settings().insert()

    def test_current_account_metadata_is_revalidated_after_configuration_save(self):
        self.new_settings().insert()
        frappe.db.set_value('Account', self.receivable, 'account_currency', 'PKR')
        with self.assertRaisesRegex(frappe.ValidationError, 'currency configuration'):
            registry.read_settings(self.other)
        frappe.db.set_value('Account', self.receivable, 'company', self.fixture['company'])
        with self.assertRaisesRegex(frappe.ValidationError, 'receivable account'):
            registry.read_settings(self.other)

    def test_native_lists_direct_read_and_creation_obey_company_scope(self):
        doc = self.new_settings().insert()
        manager = self.fixture['manager']
        frappe.set_user(manager)
        self.assertEqual(frappe.get_list(registry.COMPANY_SETTINGS, pluck='name'), [])
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc(registry.COMPANY_SETTINGS, doc.name).check_permission('read')
        with self.assertRaises(frappe.PermissionError):
            self.new_settings().insert()
        frappe.set_user('Administrator')
        self.grant_other_company()
        frappe.set_user(manager)
        self.assertIn(doc.name, frappe.get_list(registry.COMPANY_SETTINGS, pluck='name'))
        frappe.get_doc(registry.COMPANY_SETTINGS, doc.name).check_permission('read')
        scoped = frappe.get_doc(registry.COMPANY_SETTINGS, doc.name)
        scoped.minimum_balance = 321
        scoped.save()
        self.assertEqual(registry.read_settings(self.other).minimum_balance, 321)
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc(registry.COMPANY_SETTINGS, doc.name).check_permission('read')
        frappe.set_user('Guest')
        with self.assertRaises(frappe.PermissionError):
            frappe.get_list(registry.COMPANY_SETTINGS)

    def test_context_unknown_company_and_disabled_user_fail_closed(self):
        self.new_settings().insert()
        with company_context(self.other):
            self.assertEqual(registry.read_settings().company, self.other)
            with self.assertRaises(frappe.ValidationError):
                registry.read_settings(self.fixture['company'])
        with self.assertRaises(frappe.PermissionError):
            registry.read_settings('Missing Synthetic Company')
        self.grant_other_company()
        user = self.fixture['manager']
        frappe.db.set_value('User', user, 'enabled', 0)
        frappe.clear_cache(user=user)
        frappe.set_user(user)
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc(registry.COMPANY_SETTINGS, self.other).check_permission('read')

    def test_native_manager_create_then_company_revocation_and_legacy_share(self):
        self.grant_other_company()
        user = self.fixture['manager']
        frappe.set_user(user)
        doc = self.new_settings().insert()
        self.assertEqual(doc.company, self.other)
        frappe.set_user('Administrator')
        permission = frappe.db.get_value('User Permission', dict(user=user,
            allow='Company', for_value=self.other), 'name')
        frappe.delete_doc('User Permission', permission)
        frappe.clear_cache(user=user)
        frappe.set_user(user)
        self.assertEqual(frappe.get_list(registry.COMPANY_SETTINGS, pluck='name'), [])
        with self.assertRaises(frappe.PermissionError):
            doc.check_permission('read')

        frappe.set_user('Administrator')
        # Deliberately synthesize a pre-policy share in the isolated transaction.
        # Normal DocShare insertion is separately proven rejected by app hooks.
        share = frappe.get_doc(dict(doctype='DocShare', name=frappe.generate_hash(length=16),
            share_doctype=registry.COMPANY_SETTINGS, share_name=doc.name, user=user, read=1))
        share.db_insert()
        frappe.set_user(user)
        with self.assertRaises(frappe.PermissionError):
            frappe.get_list(registry.COMPANY_SETTINGS)
        with self.assertRaises(frappe.PermissionError):
            doc.check_permission('read')

    def test_selector_and_authorized_context_restrict_identity_without_currency_sum(self):
        from payment_recovery.configuration.api import get_companies
        from payment_recovery.configuration.scope import authorized_company
        self.new_settings().insert()
        frappe.set_user(self.fixture['manager'])
        before = get_companies()
        self.assertNotIn(self.other, [row['company'] for row in before['companies']])
        with self.assertRaises(frappe.PermissionError):
            with authorized_company(self.other):
                self.fail('Unauthorized company entered')
        frappe.set_user('Administrator')
        self.grant_other_company()
        frappe.set_user(self.fixture['manager'])
        result = get_companies()
        currencies = {row['company']: row['currency'] for row in result['companies']}
        self.assertEqual(currencies[self.other], 'USD')
        self.assertEqual(currencies[self.fixture['company']], 'PKR')
        with self.assertRaises(RuntimeError):
            with authorized_company(self.other):
                self.assertEqual(registry.read_settings().company, self.other)
                self.assertEqual(get_companies()['companies'],
                    [dict(company=self.other, currency='USD', is_default=False)])
                with self.assertRaises(frappe.PermissionError):
                    with authorized_company(self.fixture['company']):
                        self.fail('Cross-context company entered')
                raise RuntimeError('Synthetic context cleanup')
        self.assertIsNone(current_company())
        with self.assertRaises(frappe.PermissionError):
            with authorized_company('Missing Synthetic Company'):
                self.fail('Unconfigured company entered')

    def test_immutable_identity_direct_db_set_deletion_and_sharing(self):
        doc = self.new_settings().insert()
        with self.assertRaises(frappe.PermissionError):
            doc.db_set('minimum_balance', 321)
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc(dict(doctype='DocShare', share_doctype=registry.COMPANY_SETTINGS,
                share_name=doc.name, user=self.fixture['manager'], read=1)).insert()
        with self.assertRaises(frappe.ValidationError):
            doc.delete()
        doc.company = self.fixture['company']
        with self.assertRaises(frappe.ValidationError):
            doc.save()


if __name__ == '__main__':
    unittest.main(verbosity=2)
