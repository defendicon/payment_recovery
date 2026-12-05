"""First-owner role normalization must never permit a normal mixed reader."""
import unittest
from unittest.mock import Mock, patch

import frappe
from payment_recovery.security import sharing
from payment_recovery.security.roles import MASTER_READER, RECOVERY_ROLES


class SetupWizardSecurityTests(unittest.TestCase):
    def check(self, *, wizard=True, actor='Administrator', new=True,
              complete=False, profile=None, profiles=None, roles=None, document_wizard=False):
        values = list(roles if roles is not None else (*RECOVERY_ROLES,
            'System Manager', 'Accounts Manager', MASTER_READER))
        rows = [frappe._dict(role=role) for role in values]
        doc = Mock()
        doc.flags = frappe._dict(in_setup_wizard=document_wizard)
        doc.get.side_effect = lambda field, default=None: {
            'roles': rows, 'role_profile_name': profile,
            'role_profiles': profiles}.get(field, default)
        doc.is_new.return_value = new
        db = Mock()
        db.exists.return_value = False
        def deny(message, *args):
            raise frappe.PermissionError(message)
        with (patch.object(frappe, 'flags', frappe._dict(in_setup_wizard=wizard)),
              patch.object(frappe, 'session', frappe._dict(user=actor)),
              patch.object(frappe, 'db', db),
              patch.object(frappe, 'is_setup_complete', return_value=complete),
              patch.object(frappe, 'throw', side_effect=deny)):
            sharing.validate_reader_assignment(doc)
        return doc, db, rows

    def test_initial_native_owner_loses_only_the_restricted_reader(self):
        doc, db, rows = self.check()
        doc.set.assert_called_once_with('roles', [row for row in rows if row.role != MASTER_READER])
        db.exists.assert_not_called()
        db.commit.assert_not_called()
        db.set_value.assert_not_called()

    def test_normal_existing_profiled_and_post_setup_mixes_remain_rejected(self):
        for changes in ({'wizard': False}, {'actor': 'synthetic.owner@example.test'},
                        {'new': False}, {'complete': True}, {'profile': 'Synthetic Profile'},
                        {'profiles': [dict(role_profile='Synthetic Profile')]},
                        {'roles': [MASTER_READER, 'System Manager']}):
            with self.subTest(changes=changes), self.assertRaises(frappe.PermissionError):
                self.check(**changes)

    def test_dedicated_reader_is_not_rewritten(self):
        doc, db, _rows = self.check(wizard=False, roles=[MASTER_READER, 'Payment Recovery Officer'])
        doc.set.assert_not_called()
        self.assertEqual(db.exists.call_count, 2)

    def test_client_document_flag_cannot_enable_bootstrap_normalization(self):
        with self.assertRaises(frappe.PermissionError):
            self.check(wizard=False, document_wizard=True)

    def test_regular_administrator_is_not_rewritten(self):
        doc, db, _rows = self.check(wizard=False, roles=['System Manager', 'Accounts Manager'])
        doc.set.assert_not_called()
        db.exists.assert_not_called()
