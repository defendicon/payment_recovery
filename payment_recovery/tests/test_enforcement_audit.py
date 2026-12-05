"""Audit failure isolation; no site connection, credentials or financial writes."""
import unittest
from unittest.mock import MagicMock, patch

from payment_recovery.enforcement import audit


class EnforcementAuditTests(unittest.TestCase):
    def values(self):
        row = {key: None for key in audit.COLUMNS}
        row.update(name='synthetic-decision', outcome='BLOCK', actor='synthetic@example.invalid',
            decided_on='2026-12-05 00:00:00', customer='Synthetic Customer', exposure=100,
            approved_limit=0, has_approved_limit=0)
        return row

    def test_rejection_registers_a_copy_and_never_commits_business_connection(self):
        with patch.object(audit, 'frappe') as f, patch.object(audit, '_persist') as persist:
            values = self.values()
            audit.rejection_after_rollback(values)
            callback = f.db.after_rollback.add.call_args.args[0]
            persist.assert_not_called()
            values['exposure'] = 999
            callback()
            self.assertEqual(persist.call_args.args[0]['exposure'], 100)
            f.db.commit.assert_not_called()
            f.db.rollback.assert_not_called()
            f.db.sql.assert_not_called()

    def test_independent_connection_writes_only_fixed_audit_table_with_bound_values(self):
        connection = MagicMock()
        with patch.object(audit,'frappe') as f, patch('frappe.database.get_db',return_value=connection):
            audit._persist(self.values())
            query, values = connection.sql.call_args.args
            self.assertTrue(query.startswith('INSERT INTO `tabRecovery Sales Decision`'))
            self.assertNotIn('Synthetic Customer', query)
            self.assertIn('Synthetic Customer', values)
            connection.commit.assert_called_once_with()
            connection.close.assert_called_once_with()
            f.db.commit.assert_not_called()
            f.db.sql.assert_not_called()

    def test_audit_and_close_failure_do_not_replace_original_business_rejection(self):
        connection = MagicMock()
        connection.sql.side_effect = RuntimeError('Private query contents must not be logged')
        connection.close.side_effect = RuntimeError('Private connection contents must not be logged')
        with patch.object(audit,'frappe') as f, patch('frappe.database.get_db',return_value=connection):
            audit._persist(self.values())
            connection.commit.assert_not_called()
            self.assertEqual(f.logger.return_value.error.call_count, 2)
            self.assertNotIn('Private', str(f.logger.return_value.error.call_args_list))
            f.db.commit.assert_not_called()
