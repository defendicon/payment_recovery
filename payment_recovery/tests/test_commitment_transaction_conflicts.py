"""Do not mask InnoDB's destroyed-savepoint conflicts with error 1305."""
from unittest import TestCase
from unittest.mock import Mock, patch
from inspect import unwrap

import frappe

from payment_recovery.commitments import allocation, generation, lifecycle


class CommitmentConflictTests(TestCase):
    def test_generation_allocation_and_lifecycle_preserve_original_conflict(self):
        cases = [
            (generation, 'prepare', lambda: generation.generate('synthetic-agreement')),
            (allocation, 'prepare', lambda: allocation.apply(
                'synthetic-payment', [], 'Synthetic reason', 'synthetic-request')),
            (lifecycle, 'get_settings', lambda: unwrap(lifecycle.review_request)(
                'synthetic-request', 'Approve', 'Synthetic reason', 'synthetic-hash')),
        ]
        for module, boundary, operation in cases:
            for error_type in (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
                with self.subTest(service=module.__name__, error=error_type.__name__):
                    error = error_type('synthetic 1020')
                    db = Mock()
                    db.rollback.side_effect = RuntimeError('1305 savepoint was destroyed')
                    with patch.object(frappe, 'db', db), patch.object(module, boundary, side_effect=error):
                        with self.assertRaises(error_type) as caught:
                            operation()
                    self.assertIs(caught.exception, error)
                    db.rollback.assert_not_called()
                    db.commit.assert_not_called()
