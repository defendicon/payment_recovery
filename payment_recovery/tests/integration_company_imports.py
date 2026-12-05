"""Native Data Import validation for recovery models; private synthetic site only."""
import json
from pathlib import Path
import unittest

import frappe

from payment_recovery.tests.integration_forecasting import setup_fixture, guard
from payment_recovery.tests import integration_company_configuration as configuration


class NativeImportIntegration(unittest.TestCase):
    contents = configuration.CompanyConfigurationIntegration.contents

    @classmethod
    def setUpClass(cls):
        cls.fixture = setup_fixture()

    @classmethod
    def tearDownClass(cls):
        frappe.db.rollback()
        frappe.destroy()

    def test_native_import_validation_denies_all_standalone_recovery_models(self):
        guard()
        baseline = self.contents()
        source = Path(__file__).resolve().parents[1] / 'payment_recovery/doctype'
        models = [spec['name'] for path in source.glob('*/*.json')
                  if not (spec := json.loads(path.read_text())).get('istable')]
        self.assertGreaterEqual(len(models), 28)
        try:
            for user in ('Administrator', self.fixture['manager']):
                frappe.set_user(user)
                for model in models:
                    with self.subTest(user=user, model=model):
                        self.assertFalse(frappe.get_meta(model).allow_import)
                        # This is the installed framework's actual Data Import
                        # controller gate, before file parsing or row commits.
                        document = frappe.get_doc(dict(doctype='Data Import',
                            reference_doctype=model, import_type='Insert New Records'))
                        with self.assertRaisesRegex(frappe.ValidationError, 'Data Import is not allowed'):
                            document.validate_doctype()
            self.assertEqual(self.contents(), baseline)
        finally:
            frappe.set_user('Administrator')
            frappe.db.rollback()
        self.assertEqual(self.contents(), baseline)


if __name__ == '__main__':
    unittest.main(verbosity=2)
