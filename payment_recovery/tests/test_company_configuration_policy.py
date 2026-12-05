"""Phase 8 selection/binding contracts; no registry/runtime availability claim."""
import unittest
from payment_recovery.configuration import policy


class CompanySelectionTests(unittest.TestCase):
    def test_explicit_context_and_legacy_default_resolution(self):
        self.assertEqual(policy.resolve_company(default='Example A'), 'Example A')
        self.assertEqual(policy.resolve_company(context='Example B', default='Example A'), 'Example B')
        self.assertEqual(policy.resolve_company('Example B', default='Example A'), 'Example B')
        self.assertEqual(policy.resolve_company('Example B', context='Example B'), 'Example B')

    def test_scope_conflict_and_missing_selection_never_fall_back(self):
        with self.assertRaises(ValueError):
            policy.resolve_company('Example B', context='Example A', default='Example A')
        with self.assertRaises(ValueError):
            policy.resolve_company()

    def test_malformed_identity_cannot_become_a_default_request(self):
        for value in (False, True, 1, [], {}, ' ', 'Example A ', 'A\nB', 'A\x00B', 'A'*141):
            with self.subTest(value=value), self.assertRaises(ValueError):
                policy.resolve_company(value, default='Example A')
        self.assertEqual(policy.resolve_company('Example کمپنی'), 'Example کمپنی')

    def test_leaf_receivable_binding_is_company_exact(self):
        valid = dict(company='Example B', account_type='Receivable', is_group=0)
        policy.validate_account_binding('Example B', valid)
        for changed in ({'company':'Example A'}, {'account_type':'Cash'}, {'is_group':1}, {'is_group':None}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                policy.validate_account_binding('Example B', {**valid, **changed})
        for invalid in (None, {}, 'guessed'):
            with self.assertRaises(ValueError):
                policy.validate_account_binding('Example B', invalid)


class CompanyContextTests(unittest.TestCase):
    def test_nested_context_error_and_conflict_restore_scope(self):
        from payment_recovery.configuration.context import company_context, current_company
        self.assertIsNone(current_company())
        with self.assertRaises(RuntimeError):
            with company_context('Example A'):
                with company_context('Example A'):
                    self.assertEqual(current_company(), 'Example A')
                with self.assertRaises(ValueError):
                    with company_context('Example B'):
                        self.fail('Conflicting nested company scope was entered')
                self.assertEqual(current_company(), 'Example A')
                raise RuntimeError('synthetic scope failure')
        self.assertIsNone(current_company())

    def test_independent_async_executions_do_not_share_company_identity(self):
        import asyncio
        from payment_recovery.configuration.context import company_context, current_company
        async def read(company):
            with company_context(company):
                await asyncio.sleep(0)
                self.assertEqual(current_company(), company)
                return current_company()
        async def concurrent():
            return await asyncio.gather(read('Example A'), read('Example B'))
        self.assertEqual(asyncio.run(concurrent()), ['Example A', 'Example B'])
        self.assertIsNone(current_company())


if __name__ == '__main__':
    unittest.main()
