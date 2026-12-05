"""Job transaction isolation, durable identity and no transport replay."""
from contextlib import ExitStack
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch

import frappe

from payment_recovery.configuration import jobs
from payment_recovery.configuration.context import company_context, current_company


class CompanyJobTests(TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(frappe, 'session', frappe._dict(user='Administrator')))
        self.stack.enter_context(patch.object(frappe, 'local', frappe._dict(site='synthetic.invalid')))
        self.db = self.stack.enter_context(patch.object(frappe, 'db', Mock()))
        self.cache = self.stack.enter_context(patch.object(frappe, 'cache', MagicMock()))
        self.stack.enter_context(patch.object(jobs, 'configured_companies', return_value=['A', 'B']))
        self.stack.enter_context(patch.object(jobs, 'default_company', return_value='A'))
        self.log = self.stack.enter_context(patch.object(frappe, 'log_error'))
        def throw(message, *args):
            raise frappe.PermissionError(message)
        self.stack.enter_context(patch.object(frappe, 'throw', side_effect=throw))

    def test_failed_company_rolls_back_before_next_company_and_never_replays(self):
        pending, committed, calls = [], [], []
        self.db.rollback.side_effect = pending.clear
        self.db.commit.side_effect = lambda: (committed.extend(pending), pending.clear())
        def unit():
            identity = current_company()
            calls.append(identity)
            pending.append(identity)
            if identity == 'A':
                raise RuntimeError('Synthetic private error body must not enter logs')
            return {'status': 'SUCCESS'}
        with patch.object(frappe, 'get_attr', return_value=unit):
            result = jobs.run_companies('synthetic.unit')
        self.assertEqual(calls, ['A', 'B'])
        self.assertEqual(committed, ['B'])
        self.assertEqual(result['status'], 'PARTIAL_FAILURE')
        self.assertEqual(result['companies']['A']['error_type'], 'RuntimeError')
        self.assertNotIn('private', str(self.log.call_args))
        self.assertIsNone(current_company())

    def test_single_failure_propagates_to_rq_and_context_user_are_restored(self):
        def unit():
            frappe.session.user = 'synthetic-actor@example.invalid'
            raise RuntimeError('synthetic')
        with patch.object(frappe, 'get_attr', return_value=unit), patch.object(
                frappe, 'set_user', side_effect=lambda user: setattr(frappe.session, 'user', user)):
            with self.assertRaises(RuntimeError):
                jobs.run_companies('synthetic.unit', company='B')
        self.assertEqual(frappe.session.user, 'Administrator')
        self.assertIsNone(current_company())
        self.db.commit.assert_called_once()  # Sanitized failure evidence only.

    def test_explicit_scope_does_not_enumerate_other_work_or_fall_back(self):
        unit = Mock(side_effect=lambda: {'status': 'SUCCESS', 'company': current_company()})
        with patch.object(frappe, 'get_attr', return_value=unit):
            self.assertEqual(jobs.run_companies('synthetic.unit', 'B')['company'], 'B')
            with self.assertRaises(frappe.PermissionError):
                jobs.run_companies('synthetic.unit', 'C')
            with company_context('A'):
                with self.assertRaises(ValueError):
                    jobs.run_companies('synthetic.unit', 'B')
        self.assertEqual(unit.call_count, 1)

    def test_interactive_identity_cannot_enumerate_or_mutate_transactions(self):
        frappe.session.user = 'synthetic-manager@example.invalid'
        with self.assertRaises(frappe.PermissionError):
            jobs.run_companies('synthetic.unit')
        self.db.rollback.assert_not_called()
        self.db.commit.assert_not_called()

    def test_fresh_site_without_configured_company_is_disabled(self):
        with patch.object(jobs, 'configured_companies', return_value=[]), patch.object(
                jobs, 'default_company', return_value=None), patch.object(frappe, 'get_attr') as method:
            self.assertEqual(jobs.scheduled_forecast_cycle(), {'status': 'DISABLED'})
        method.assert_not_called()
        self.db.commit.assert_not_called()

    def test_locks_are_company_and_site_specific(self):
        with company_context('A'):
            first = jobs.company_lock_name('work')
            self.assertEqual(first, jobs.company_lock_name('work'))
            frappe.local.site = 'other.invalid'
            self.assertNotEqual(first, jobs.company_lock_name('work'))
        frappe.local.site = 'synthetic.invalid'
        with company_context('B'):
            self.assertNotEqual(first, jobs.company_lock_name('work'))
        self.assertEqual(jobs.company_lock_name('work'), 'work')

    def test_old_queued_work_resolves_source_and_rejects_forged_binding(self):
        self.db.get_value.return_value = 'B'
        seen = []
        @jobs.bound_company_job('Synthetic Source', 'source')
        def unit(source, company=None):
            seen.append(current_company())
            return 'done'
        self.assertEqual(unit('synthetic-id'), 'done')
        self.assertEqual(unit('synthetic-id', company='B'), 'done')
        with self.assertRaises(frappe.PermissionError):
            unit('synthetic-id', company='A')
        with company_context('A'):
            with self.assertRaises(frappe.PermissionError):
                unit('synthetic-id')
        self.db.get_value.return_value = None
        with self.assertRaises(frappe.PermissionError):
            unit('missing')
        self.assertEqual(seen, ['B', 'B'])
        self.assertIsNone(current_company())

    def test_nested_partial_company_is_preserved_in_overall_result(self):
        def unit():
            return {'status': 'PARTIAL_FAILURE' if current_company() == 'B' else 'SUCCESS'}
        with patch.object(frappe, 'get_attr', return_value=unit):
            result = jobs.run_companies('synthetic.unit')
        self.assertEqual(result['status'], 'PARTIAL_FAILURE')
        self.assertEqual(result['companies']['A']['status'], 'SUCCESS')
        self.assertEqual(result['companies']['B']['status'], 'PARTIAL_FAILURE')
