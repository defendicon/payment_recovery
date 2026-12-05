"""Company API argument visibility, authorization and cleanup without a database."""
from contextlib import contextmanager
from inspect import signature
import unittest
from unittest.mock import patch

from payment_recovery.configuration.context import company_context, current_company
from payment_recovery.configuration.scope import company_endpoint


class CompanyEndpointTests(unittest.TestCase):
    def test_explicit_signature_positional_keyword_and_nested_cleanup(self):
        observed = []

        @contextmanager
        def authorize(company=None, *, capability):
            observed.append((company, capability))
            with company_context(company or 'Synthetic Default') as selected:
                yield selected

        @company_endpoint(capability='manage_settings')
        def endpoint(value, company=None):
            if value == 'fail':
                raise RuntimeError('Synthetic request failure')
            return current_company(), value

        self.assertEqual(list(signature(endpoint).parameters), ['value', 'company'])
        with patch('payment_recovery.configuration.scope.authorized_company', authorize):
            self.assertEqual(endpoint(1), ('Synthetic Default', 1))
            self.assertEqual(endpoint(2, 'Synthetic Other'), ('Synthetic Other', 2))
            self.assertEqual(endpoint(3, company='Synthetic Other'), ('Synthetic Other', 3))
            with self.assertRaises(RuntimeError):
                endpoint('fail', company='Synthetic Other')
            with company_context('Synthetic Default'):
                with self.assertRaises(ValueError):
                    endpoint(1, company='Synthetic Other')
        self.assertEqual(observed[0], (None, 'manage_settings'))
        self.assertIsNone(current_company())

    def test_missing_explicit_company_parameter_is_rejected(self):
        with self.assertRaises(TypeError):
            company_endpoint()(lambda value: value)


if __name__ == '__main__':
    unittest.main()
