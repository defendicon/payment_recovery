"""Native identity invariants; private synthetic socket site only."""
import unittest
from uuid import uuid4

import frappe
from frappe.model.document import Document

from payment_recovery.account_identity import new_recovery_key, preflight, inspect_constraint
from payment_recovery.tests import integration_company_configuration as configuration


class AccountIdentityIntegration(unittest.TestCase):
    # Reuse guarded fixture and full owner-settings/six-financial-table hashes,
    # without inheriting the configuration test cases.
    setUpClass = classmethod(configuration.CompanyConfigurationIntegration.setUpClass.__func__)
    tearDownClass = classmethod(configuration.CompanyConfigurationIntegration.tearDownClass.__func__)
    setUp = configuration.CompanyConfigurationIntegration.setUp
    tearDown = configuration.CompanyConfigurationIntegration.tearDown
    contents = configuration.CompanyConfigurationIntegration.contents
    new_settings = configuration.CompanyConfigurationIntegration.new_settings
    def test_native_duplicate_pair_rejected_despite_different_key(self):
        original = frappe.get_doc('Customer Recovery Account', self.fixture['accounts'][0])
        before = original.as_dict()
        with self.assertRaises(frappe.UniqueValidationError):
            frappe.get_doc(dict(doctype=original.doctype, company=original.company,
                customer=original.customer, recovery_key='different-' + uuid4().hex)).insert()
        self.assertEqual(frappe.get_doc(original.doctype, original.name).as_dict(), before)

    def test_native_identity_is_immutable_including_ignore_validate_and_db_set(self):
        name = self.fixture['accounts'][0]
        original = frappe.get_doc('Customer Recovery Account', name).as_dict()
        for field, value in (('company', self.other), ('customer', self.fixture['customers'][1]),
                             ('recovery_key', 'forged-key-' + uuid4().hex)):
            for mode in ('save', 'ignore_validate', 'db_set', 'base_db_set'):
                with self.subTest(field=field, mode=mode):
                    doc = frappe.get_doc('Customer Recovery Account', name)
                    with self.assertRaisesRegex(frappe.ValidationError, 'cannot be changed'):
                        if mode == 'db_set':
                            doc.db_set(field, value)
                        elif mode == 'base_db_set':
                            Document.db_set(doc, {field: value})
                        else:
                            doc.set(field, value)
                            doc.flags.ignore_validate = mode == 'ignore_validate'
                            doc.save(ignore_permissions=True)
                    self.assertEqual(frappe.get_doc(doc.doctype, name).as_dict(), original)

    def test_new_pair_key_and_same_customer_other_company_preserve_history(self):
        self.new_settings().insert()
        name = self.fixture['accounts'][0]
        before = frappe.get_doc('Customer Recovery Account', name).as_dict()
        history = frappe.db.sql('SELECT * FROM `tabRecovery Assignment Log` ORDER BY name', as_dict=True)
        doc = frappe.get_doc(dict(doctype='Customer Recovery Account', company=self.other,
            customer=self.fixture['customers'][0])).insert()
        self.assertEqual(doc.recovery_key, new_recovery_key(doc.company, doc.customer))
        doc.priority = 'High'
        doc.save()
        doc.db_set('priority', 'Normal')
        self.assertEqual(frappe.get_doc('Customer Recovery Account', name).as_dict(), before)
        self.assertEqual(frappe.db.sql('SELECT * FROM `tabRecovery Assignment Log` ORDER BY name',
                                      as_dict=True), history)

    def test_database_constraint_denies_raw_different_key_bypass(self):
        self.assertEqual(inspect_constraint(), 'VALID')
        original = frappe.get_doc('Customer Recovery Account', self.fixture['accounts'][0])
        with self.assertRaises(frappe.UniqueValidationError):
            frappe.get_doc(dict(doctype=original.doctype, name=uuid4().hex,
                company=original.company, customer=original.customer,
                recovery_key='raw-' + uuid4().hex)).db_insert()
        self.assertEqual(preflight()['duplicate_pairs'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
