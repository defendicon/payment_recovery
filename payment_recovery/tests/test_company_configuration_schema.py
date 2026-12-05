"""Prevent setting-field drift and accidental activation in new company records."""
import json
import unittest
from pathlib import Path


class CompanyConfigurationSchemaTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1] / 'payment_recovery' / 'doctype'
        self.legacy = json.loads((root / 'payment_recovery_settings/payment_recovery_settings.json').read_text())
        self.company = json.loads((root / 'recovery_company_settings/recovery_company_settings.json').read_text())

    def test_all_legacy_fields_preserve_type_options_and_validation_metadata(self):
        fields = {field['fieldname']: field for field in self.company['fields']}
        for field in self.legacy['fields']:
            other = fields[field['fieldname']]
            for key in ('fieldtype', 'options', 'reqd', 'read_only', 'permlevel'):
                self.assertEqual(field.get(key), other.get(key), (field['fieldname'], key))
        self.assertEqual(set(fields) - {field['fieldname'] for field in self.legacy['fields']}, {'company_currency'})

    def test_new_company_automation_is_off_and_identity_is_unique(self):
        fields = {field['fieldname']: field for field in self.company['fields']}
        for name, field in fields.items():
            if name == 'enabled' or name.startswith('enable_'):
                self.assertEqual(field['default'], '0', name)
        self.assertEqual(fields['company']['unique'], 1)
        self.assertEqual(self.company['autoname'], 'field:company')
        self.assertFalse(self.company.get('allow_rename'))
        self.assertFalse(self.company.get('issingle'))
        self.assertEqual({p['role'] for p in self.company['permissions']},
                         {'System Manager', 'Payment Recovery Administrator'})
        self.assertFalse(any(p.get('delete') or p.get('share') or p.get('export')
                             for p in self.company['permissions']))
