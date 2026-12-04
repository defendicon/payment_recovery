"""Scheduler transaction tests; no Redis, database, jobs or external sends."""
import unittest
from contextlib import ExitStack
from unittest.mock import Mock, patch, MagicMock

import frappe
from payment_recovery.forecasting import scheduler


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.settings = frappe._dict(enabled=1, enable_forecasting=1,
            enable_forecast_snapshots=1, enable_automatic_forecast=1, forecast_horizon=30)
        self.stack.enter_context(patch.object(scheduler, 'get_settings', return_value=self.settings))
        self.stack.enter_context(patch.object(frappe, 'session', frappe._dict(user='Administrator')))
        self.stack.enter_context(patch.object(frappe, 'local', frappe._dict(site='synthetic.invalid')))
        self.db = self.stack.enter_context(patch.object(frappe, 'db', Mock()))
        self.cache = self.stack.enter_context(patch.object(frappe, 'cache', MagicMock()))
        self.create = self.stack.enter_context(patch.object(scheduler, 'create_snapshot',
            return_value={'status': 'CREATED', 'snapshot': 'synthetic-snapshot'}))
        self.stack.enter_context(patch.object(frappe, 'log_error'))
        self.stack.enter_context(patch.object(frappe, 'get_traceback', return_value='synthetic failure'))
        self.stack.enter_context(patch.object(frappe, 'throw', side_effect=ValueError))

    def test_all_dependencies_must_be_enabled(self):
        for flag in ('enabled','enable_forecasting','enable_forecast_snapshots','enable_automatic_forecast'):
            self.settings[flag] = 0
            self.assertEqual(scheduler.scheduled_forecast_cycle(), {'status': 'DISABLED'})
            self.settings[flag] = 1
        self.create.assert_not_called()
        self.db.commit.assert_not_called()
        self.cache.lock.assert_not_called()

    def test_commit_happens_inside_site_lock(self):
        order=[]
        self.cache.lock.return_value.__enter__.side_effect=lambda: order.append('lock')
        self.cache.lock.return_value.__exit__.side_effect=lambda *args: order.append('unlock')
        self.create.side_effect=lambda *args, **kwargs: order.append('create') or {'status':'CREATED'}
        self.db.commit.side_effect=lambda: order.append('commit')
        self.assertEqual(scheduler.scheduled_forecast_cycle(), {'status':'CREATED'})
        self.assertEqual(order, ['lock','create','commit','unlock'])
        self.cache.lock.assert_called_once_with('payment_recovery_forecast:synthetic.invalid',
            timeout=1800, blocking_timeout=1)

    def test_duplicate_uses_service_integrity_and_commits_lock_transaction(self):
        self.create.return_value={'status':'ALREADY_EXISTS','snapshot':'manual-synthetic'}
        self.assertEqual(scheduler.scheduled_forecast_cycle()['snapshot'], 'manual-synthetic')
        self.db.exists.assert_not_called()
        self.db.commit.assert_called_once()

    def test_failure_rolls_back_and_releases_redis_lock(self):
        self.create.side_effect=RuntimeError('synthetic failure')
        with self.assertRaises(RuntimeError):
            scheduler.scheduled_forecast_cycle()
        self.db.rollback.assert_called_once()
        self.db.commit.assert_not_called()
        self.cache.lock.return_value.__exit__.assert_called_once()

    def test_non_scheduler_identity_cannot_run(self):
        frappe.session.user='synthetic@example.invalid'
        with self.assertRaises(ValueError):
            scheduler.scheduled_forecast_cycle()
        self.create.assert_not_called()
        self.db.commit.assert_not_called()

    def test_wrapped_database_conflict_restarts_job_transaction(self):
        for error in (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
            with self.subTest(error=error):
                self.db.reset_mock()
                self.create.side_effect = [error('synthetic transaction conflict'), {'status':'CREATED'}]
                self.assertEqual(scheduler.scheduled_forecast_cycle(), {'status':'CREATED'})
                self.db.rollback.assert_called_once()
                self.db.commit.assert_called_once()

    def test_conflict_retries_are_bounded(self):
        self.create.side_effect = frappe.QueryDeadlockError('synthetic conflict')
        with self.assertRaises(frappe.QueryDeadlockError):
            scheduler.scheduled_forecast_cycle()
        self.assertEqual(self.create.call_count, 3)
        self.assertEqual(self.db.rollback.call_count, 3)
        self.db.commit.assert_not_called()


if __name__ == '__main__':
    unittest.main()
