"""Site-free transactional service tests with synthetic snapshot identifiers."""
import unittest
from contextlib import ExitStack
from unittest.mock import Mock, patch

import frappe
from payment_recovery.forecasting import retention, retention_audit, snapshots


class RetentionTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.settings = frappe._dict(company='Synthetic Company', enabled=1,
            enable_forecasting=1, enable_forecast_snapshots=1,
            enable_forecast_retention=1, forecast_retention_days=365)
        self.db = Mock()
        self.db.sql.return_value = [('Synthetic Company',)]
        self.stack.enter_context(patch.object(frappe, 'db', self.db))
        self.stack.enter_context(patch.object(retention, 'get_settings', return_value=self.settings))
        self.scope = self.stack.enter_context(patch.object(retention, 'require_full_company'))
        self.rows = self.stack.enter_context(patch.object(frappe, 'get_all', return_value=[]))
        self.stack.enter_context(patch.object(retention, 'today', return_value='2026-12-04'))
        self.audit = self.stack.enter_context(patch.object(retention_audit, 'record_deletion'))
        self.verify = self.stack.enter_context(patch.object(snapshots, 'verify_snapshot'))
        self.delete = self.stack.enter_context(patch.object(frappe, 'delete_doc'))
        self.stack.enter_context(patch.object(frappe, 'logger', return_value=Mock()))
        self.doc = frappe._dict(name='synthetic-snapshot', snapshot_hash='a'*64)
        self.get_doc = self.stack.enter_context(patch.object(frappe, 'get_doc', return_value=self.doc))

    def candidates(self):
        self.rows.return_value = [frappe._dict(name=self.doc.name)]

    def test_preview_is_read_only_and_bounded_with_strict_cutoffs(self):
        self.candidates()
        result = retention.run_retention()
        self.assertEqual(result['eligible_in_batch'], 1)
        self.assertEqual(result['deleted'], 0)
        self.audit.assert_not_called()
        self.delete.assert_not_called()
        self.db.savepoint.assert_not_called()
        query = self.rows.call_args.kwargs
        self.assertEqual(query['limit_page_length'], 100)
        self.assertEqual(query['filters']['forecast_date'], ['<', '2025-12-04'])
        self.assertEqual(query['filters']['to_date'], ['<', '2026-12-04'])
        self.assertEqual(query['filters']['company'], 'Synthetic Company')

    def test_each_dependency_disables_destructive_retention(self):
        for flag in ('enabled', 'enable_forecasting', 'enable_forecast_snapshots', 'enable_forecast_retention'):
            self.settings[flag] = 0
            self.assertEqual(retention.run_retention(False), {'status': 'DISABLED'})
            self.settings[flag] = 1
        self.rows.assert_not_called()
        self.delete.assert_not_called()

    def test_audit_and_delete_run_inside_authorized_savepoint_without_commit(self):
        self.candidates()
        def audit(doc, cutoff, days):
            self.assertEqual(retention.AUTHORIZED_RETENTION.get(), doc.name)
            self.assertEqual(days, 365)
        self.audit.side_effect = audit
        result = retention.run_retention(False)
        self.assertEqual(result['deleted'], 1)
        self.verify.assert_called_once_with(self.doc)
        self.db.savepoint.assert_called_once()
        self.db.commit.assert_not_called()
        self.assertIsNone(retention.AUTHORIZED_RETENTION.get())

    def test_audit_failure_prevents_deletion_and_rolls_back(self):
        self.candidates()
        self.audit.side_effect = RuntimeError('synthetic audit failure')
        with self.assertRaises(RuntimeError):
            retention.run_retention(False)
        self.delete.assert_not_called()
        self.assertIsNone(retention.AUTHORIZED_RETENTION.get())
        self.db.rollback.assert_called_once_with(save_point=self.db.savepoint.call_args.args[0])

    def test_delete_failure_rolls_back_audit(self):
        self.candidates()
        self.delete.side_effect = RuntimeError('synthetic delete failure')
        with self.assertRaises(RuntimeError):
            retention.run_retention(False)
        self.audit.assert_called_once()
        self.db.rollback.assert_called_once()
        self.assertIsNone(retention.AUTHORIZED_RETENTION.get())

    def test_database_conflict_is_not_masked_by_missing_savepoint(self):
        self.candidates()
        self.delete.side_effect = frappe.QueryDeadlockError('synthetic deadlock')
        self.db.rollback.side_effect = RuntimeError('savepoint no longer exists')
        with self.assertRaises(frappe.QueryDeadlockError):
            retention.run_retention(False)
        self.db.rollback.assert_not_called()
        self.assertIsNone(retention.AUTHORIZED_RETENTION.get())

    def test_tampered_payload_fails_before_audit_or_deletion(self):
        self.candidates()
        self.verify.side_effect = ValueError('integrity mismatch')
        with self.assertRaises(ValueError):
            retention.run_retention(False)
        self.audit.assert_not_called()
        self.delete.assert_not_called()
        self.db.rollback.assert_called_once()

    def test_permission_failure_prevents_even_preview(self):
        self.scope.side_effect = PermissionError('denied')
        with self.assertRaises(PermissionError):
            retention.run_retention()
        self.rows.assert_not_called()

    def test_successful_retry_has_no_candidate_and_no_duplicate_audit(self):
        self.candidates()
        retention.run_retention(False)
        self.rows.return_value = []
        self.assertEqual(retention.run_retention(False)['deleted'], 0)
        self.audit.assert_called_once()

    def test_invalid_dry_run_rejected_before_settings(self):
        with patch.object(frappe, 'throw', side_effect=ValueError):
            for value in (0, 1, 'false', None):
                with self.assertRaises(ValueError):
                    retention.run_retention(value)


if __name__ == '__main__':
    unittest.main()
