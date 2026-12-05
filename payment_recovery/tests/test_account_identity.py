import unittest
from unittest.mock import patch

from payment_recovery import account_identity as identity
from payment_recovery.account_identity import new_recovery_key


class RecoveryKeyTests(unittest.TestCase):
    def test_bounded_unicode_and_delimiter_safe_new_keys(self):
        self.assertNotEqual(new_recovery_key('A|B', 'C'), new_recovery_key('A', 'B|C'))
        self.assertNotEqual(new_recovery_key('A::B', 'C'), new_recovery_key('A', 'B::C'))
        key = new_recovery_key('کمپنی' * 28, 'Customer' * 20)
        self.assertEqual(len(key), 67)
        self.assertEqual(key, new_recovery_key('کمپنی' * 28, 'Customer' * 20))
        self.assertNotEqual(key, new_recovery_key('Other company', 'Customer' * 20))

    def test_duplicate_or_incomplete_preflight_aborts_before_any_ddl(self):
        for duplicates, incomplete in ((2, 0), (0, 1)):
            with self.subTest(duplicates=duplicates, incomplete=incomplete), \
                    patch.object(identity, 'frappe') as f, patch.object(identity, '_', side_effect=lambda value: value):
                f.db.table_exists.return_value = True
                f.db.sql.side_effect = [[(duplicates,)], [(incomplete,)]]
                f.throw.side_effect = RuntimeError('identity review required')
                with self.assertRaisesRegex(RuntimeError, 'identity review required'):
                    identity.ensure_constraint()
                self.assertEqual(f.db.sql.call_count, 2)
                f.db.commit.assert_not_called()
                message = f.throw.call_args.args[0]
                self.assertIn('no automatic repair', message)

    def test_existing_mismatched_constraint_fails_without_replacement(self):
        with patch.object(identity, 'preflight'), patch.object(identity, 'inspect_constraint', return_value='MISMATCH'), \
                patch.object(identity, 'frappe') as f, patch.object(identity, '_', side_effect=lambda value: value):
            f.throw.side_effect = RuntimeError('mismatched definition')
            with self.assertRaisesRegex(RuntimeError, 'mismatched definition'):
                identity.ensure_constraint()
            f.db.commit.assert_not_called()
            f.db.sql.assert_not_called()
