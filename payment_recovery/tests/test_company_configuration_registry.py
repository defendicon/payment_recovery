"""Compatibility and transaction ownership at the new Single identity guard."""
import unittest
from unittest.mock import Mock, patch

from payment_recovery.configuration import registry


class CompanyRegistryTests(unittest.TestCase):
    def test_legacy_settings_save_before_schema_sync_has_no_new_table_dependency(self):
        db = Mock()
        db.table_exists.return_value = False
        with patch.object(registry.frappe, 'db', db):
            registry.validate_legacy_identity(Mock(company='Example A'))
        db.table_exists.assert_called_once_with(registry.COMPANY_SETTINGS)
        db.get_value.assert_not_called()
        db.commit.assert_not_called()
        db.rollback.assert_not_called()

    def test_post_schema_identity_guard_uses_current_reads_without_transaction_retry(self):
        db = Mock()
        db.table_exists.return_value = True
        db.get_value.side_effect = ['Example A', None]
        with patch.object(registry.frappe, 'db', db):
            registry.validate_legacy_identity(Mock(company='Example B'))
        self.assertEqual(db.get_value.call_count, 2)
        first, second = db.get_value.call_args_list
        self.assertEqual(first.args, ('Singles', {'doctype': registry.SINGLE, 'field': 'company'}, 'value'))
        self.assertTrue(first.kwargs['for_update'])
        self.assertEqual(second.args, (registry.COMPANY_SETTINGS, {'company': 'Example B'}, 'name'))
        self.assertTrue(second.kwargs['for_update'])
        db.commit.assert_not_called()
        db.rollback.assert_not_called()


class ReceivableDefaults(unittest.TestCase):
    def test_default_and_explicit_account(self):
        import frappe
        db = Mock()
        account = frappe._dict(company="A", account_type="Receivable", is_group=0, account_currency="PKR")
        with patch.object(registry.frappe, "db", db):
            settings = frappe._dict(company="A", receivable_account="")
            db.get_value.side_effect = ["AR-A", account, "PKR"]
            registry.resolve_receivable(settings, "A")
            self.assertEqual(settings.receivable_account, "AR-A")
            self.assertEqual(db.get_value.call_args_list[0].args, ("Company", "A", "default_receivable_account"))
            settings.receivable_account = "Manual"
            db.get_value.side_effect = [account, "PKR"]
            registry.resolve_receivable(settings, "A")
            self.assertEqual(settings.receivable_account, "Manual")
            db.set_value.assert_not_called()

    def test_invalid_default_is_rejected(self):
        import frappe
        db = Mock()
        with (patch.object(registry.frappe, "db", db),
              patch.object(registry.frappe, "throw", side_effect=ValueError),
              patch.object(registry, "_", side_effect=lambda s:s)):
            for change in [None, dict(company="B"), dict(account_type="Bank"), dict(is_group=1),
                           dict(disabled=1), dict(account_currency="USD")]:
                account = frappe._dict(company="A", account_type="Receivable", is_group=0, account_currency="PKR")
                account.update(change or {})
                db.get_value.side_effect = ["AR-A" if change else None, account, "PKR"]
                with self.assertRaises(ValueError):
                    registry.resolve_receivable(frappe._dict(company="A", receivable_account=None), "A")
