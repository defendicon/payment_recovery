"""Database-free regressions. Run with unittest; never connects to a site."""

import unittest
from contextvars import Context
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch

import frappe

from payment_recovery import assignment, assignment_log
from payment_recovery.forecasting import baseline
from payment_recovery.payment_recovery.doctype.recovery_assignment_log import recovery_assignment_log as controller
from payment_recovery.payment_recovery.doctype.recovery_assignment_log.recovery_assignment_log import (
    RecoveryAssignmentLog,
)


class AssignmentLogTests(unittest.TestCase):
    def setUp(self):
        self.actor = "manager@example.test"
        self.officer = "officer@example.test"
        self.now = datetime(2026, 12, 4, 12)
        self.account = frappe._dict(
            name="ACCOUNT-TEST", company="Test Company", customer="Test Customer",
            customer_name="Test Customer", assigned_user=self.officer,
            recovery_status="Active", modified=self.now,
        )
        self.db = Mock()
        self.db.get_value.return_value = self.account
        self.db.exists.return_value = True
        self.patches = [
            patch.object(frappe, "db", self.db),
            patch.object(frappe, "session", SimpleNamespace(user=self.actor)),
            patch.object(frappe, "throw", self.throw),
            patch.object(controller, "_", lambda message: message),
            patch.object(assignment_log, "now_datetime", return_value=self.now),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    @staticmethod
    def throw(message, exc=frappe.ValidationError, **kwargs):
        raise exc(message)

    def document(self, **changes):
        doc = RecoveryAssignmentLog.__new__(RecoveryAssignmentLog)
        doc.__dict__.update(
            doctype="Recovery Assignment Log", recovery_account=self.account.name,
            company=self.account.company, customer=self.account.customer,
            previous_officer="former@example.test", new_officer=self.officer,
            assigned_by=self.actor, assigned_on=self.now, reason="Test reassignment",
            commitments_updated=0, flags=frappe._dict(),
        )
        doc.__dict__.update(changes)
        doc.is_new = lambda: True
        return doc

    def authorize(self, doc):
        token = assignment_log.AUTHORIZED_LOG.set((doc, self.actor, self.now))
        self.addCleanup(assignment_log.AUTHORIZED_LOG.reset, token)

    def test_direct_insert_denied_even_with_serializable_flags(self):
        doc = self.document()
        doc.flags.update(ignore_permissions=True, ignore_validate=True, authorized=True)
        for hook in (doc.before_insert, doc.before_validate, doc.validate):
            with self.assertRaises(frappe.PermissionError):
                hook()

    def test_identity_guard_rejects_another_object_and_empty_context(self):
        original = self.document()
        self.authorize(original)
        original.validate()
        with self.assertRaises(frappe.PermissionError):
            self.document().validate()
        with self.assertRaises(frappe.PermissionError):
            Context().run(original.validate)

    def test_append_only_even_inside_authorized_context(self):
        doc = self.document()
        self.authorize(doc)
        for hook in (doc.before_change, doc.on_trash):
            with self.assertRaises(frappe.PermissionError):
                hook()
        doc.is_new = lambda: False
        with self.assertRaises(frappe.PermissionError):
            doc.before_validate()

    def test_scope_actor_time_and_input_tampering(self):
        cases = [
            {"recovery_account": None}, {"company": "Other Company"}, {"customer": "Other Customer"},
            {"new_officer": "other@example.test"}, {"assigned_by": "Guest"},
            {"assigned_on": self.now - timedelta(days=1)}, {"assigned_on": None},
            {"reason": " "}, {"reason": "x" * 1001},
            {"commitments_updated": -1}, {"commitments_updated": 0.5},
            {"commitments_updated": True},
        ]
        for changes in cases:
            with self.subTest(changes=changes):
                doc = self.document(**changes)
                token = assignment_log.AUTHORIZED_LOG.set((doc, self.actor, self.now))
                try:
                    with self.assertRaises(frappe.ValidationError):
                        doc.validate()
                finally:
                    assignment_log.AUTHORIZED_LOG.reset(token)

    def test_missing_account_or_user_denied(self):
        doc = self.document()
        self.authorize(doc)
        self.db.get_value.return_value = None
        with self.assertRaises(frappe.ValidationError):
            doc.validate()
        self.db.get_value.return_value = self.account
        self.db.exists.return_value = False
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_baseline_self_transition_and_unassigned_previous_allowed(self):
        for previous in (None, self.officer):
            doc = self.document(previous_officer=previous)
            token = assignment_log.AUTHORIZED_LOG.set((doc, self.actor, self.now))
            try:
                doc.validate()
            finally:
                assignment_log.AUTHORIZED_LOG.reset(token)

    def test_writer_stamps_actor_time_and_resets_on_success_and_failure(self):
        for failure in (False, True):
            doc = self.document(assigned_by="forged@example.test", assigned_on=self.now - timedelta(days=1))
            def insert(**kwargs):
                self.assertTrue(kwargs["ignore_permissions"])
                doc.validate()
                if failure:
                    raise RuntimeError("synthetic failure")
                return doc
            doc.insert = insert
            with patch.object(frappe, "get_doc", return_value=doc):
                if failure:
                    with self.assertRaises(RuntimeError):
                        assignment_log.insert_assignment_log({})
                else:
                    self.assertIs(assignment_log.insert_assignment_log({}), doc)
            self.assertIsNone(assignment_log.AUTHORIZED_LOG.get())
            self.assertEqual(doc.assigned_by, self.actor)
            self.assertEqual(doc.assigned_on, self.now)

    def test_writer_restores_outer_authorization(self):
        outer = self.document()
        self.authorize(outer)
        doc = self.document()
        def insert(**kwargs):
            self.assertIs(assignment_log.AUTHORIZED_LOG.get()[0], doc)
            doc.validate()
            return doc
        doc.insert = insert
        with patch.object(frappe, "get_doc", return_value=doc):
            assignment_log.insert_assignment_log({})
        self.assertIs(assignment_log.AUTHORIZED_LOG.get()[0], outer)

    def test_ignore_validate_still_runs_guard_in_framework_dispatch(self):
        doc = self.document()
        doc._action = "save"
        doc.flags.ignore_validate = True
        doc.reset_seen = Mock()
        # Exercise Frappe's dispatch ordering without loading hooks or site metadata.
        doc.run_method = lambda method: getattr(doc, method)()
        with self.assertRaises(frappe.PermissionError):
            doc.run_before_save_methods()

    def test_baseline_preview_apply_and_existing_history(self):
        settings = frappe._dict(company=self.account.company)
        self.db.sql.side_effect = [[self.account], []]
        self.db.exists.return_value = False
        with (
            patch.object(baseline, "get_settings", return_value=settings),
            patch.object(baseline, "require_full_company"),
            patch.object(baseline, "permitted_accounts", return_value=[self.account]),
            patch.object(baseline, "insert_assignment_log") as writer,
        ):
            self.assertEqual(baseline.establish_assignment_baseline()["created"], 0)
            writer.assert_not_called()
            self.assertEqual(baseline.establish_assignment_baseline(False)["created"], 1)
            values = writer.call_args.args[0]
            self.assertEqual(values["previous_officer"], values["new_officer"])
            self.assertNotIn("assigned_on", values)
            self.db.sql.side_effect = [[self.account], [("EXISTING",)]]
            self.assertEqual(baseline.establish_assignment_baseline(False)["created"], 0)
            self.assertEqual(writer.call_count, 1)

    def test_assignment_conflict_survives_destroyed_savepoint(self):
        self.db.sql.side_effect = frappe.QueryDeadlockError('synthetic deadlock')
        self.db.rollback.side_effect = RuntimeError('savepoint destroyed')
        with (
            patch.object(assignment, 'check_access', return_value=frappe._dict(company=self.account.company)),
            patch('payment_recovery.configuration.scope.authorize_company', return_value=self.account.company),
            patch.object(assignment, 'validate_officer'),
        ):
            with self.assertRaises(frappe.QueryDeadlockError):
                assignment.assign_customers([self.account.name], self.officer, 'Synthetic race',
                    False, {self.account.name:'a'*64})
        self.db.rollback.assert_not_called()

    def test_assignment_preview_apply_and_unchanged(self):
        account = SimpleNamespace(**self.account)
        account.assigned_user = "former@example.test"
        account.check_permission = Mock()
        account.save = Mock()
        with (
            patch.object(assignment, "check_access", return_value=frappe._dict(company=account.company)),
            patch('payment_recovery.configuration.scope.authorize_company', return_value=account.company),
            patch.object(assignment, "require_account"),
            patch.object(assignment, "validate_officer"),
            patch.object(frappe, "get_doc", return_value=account),
            patch.object(frappe, "get_all", return_value=[]),
            patch.object(assignment, "insert_assignment_log") as writer,
        ):
            preview = assignment.assign_customers([account.name], self.officer, "Test")
            writer.assert_not_called()
            result = assignment.assign_customers(
                [account.name], self.officer, "Test", False, preview["versions"]
            )
            self.assertEqual(result["assignments"], 1)
            self.assertEqual(writer.call_args.args[0]["previous_officer"], "former@example.test")
            preview = assignment.assign_customers([account.name], self.officer, "Test")
            result = assignment.assign_customers(
                [account.name], self.officer, "Test", False, preview["versions"]
            )
            self.assertEqual(result["unchanged"], 1)
            self.assertEqual(writer.call_count, 1)


if __name__ == "__main__":
    unittest.main()
