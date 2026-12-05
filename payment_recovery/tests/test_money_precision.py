"""The cent contract cannot silently reinterpret native precision policies."""
import unittest
from unittest.mock import Mock, patch

import frappe
from payment_recovery.configuration import precision


class MoneyPrecisionTests(unittest.TestCase):
    def check(self, native_precision=2, *, override=None, currency='PKR', account='PKR'):
        field = frappe._dict(fieldtype='Currency', precision=override)
        meta = Mock(fields=[field])
        meta.get_field.return_value = field
        db = Mock()
        db.get_value.return_value = currency
        def deny(message):
            raise frappe.ValidationError(message)
        with (patch.object(frappe, 'db', db), patch.object(frappe, 'get_meta', return_value=meta),
              patch.object(precision, '_', side_effect=lambda message: message),
              patch.object(frappe, 'throw', side_effect=deny),
              patch.object(precision, 'get_field_precision',
                  side_effect=lambda df, **kwargs: int(df.precision) if df.precision else native_precision)):
            result = precision.require_supported_precision('Synthetic Company', account_currency=account)
            db.sql.assert_not_called()
            db.commit.assert_not_called()
            db.set_value.assert_not_called()
            return result

    def test_two_decimals_and_explicit_two_remain_supported(self):
        self.assertEqual(self.check(), 'PKR')
        self.assertEqual(self.check(override='2'), 'PKR')

    def test_zero_three_and_higher_native_precision_are_rejected(self):
        for digits in (0, 1, 3, 4, 6, 9):
            with self.subTest(digits=digits), self.assertRaises(frappe.ValidationError):
                self.check(digits)

    def test_custom_amount_precision_cannot_bypass_native_two(self):
        for digits in ('0', '3', '6'):
            with self.subTest(digits=digits), self.assertRaises(frappe.ValidationError):
                self.check(override=digits)

    def test_missing_or_mismatched_company_currency_is_rejected(self):
        for currency, account in ((None, 'PKR'), ('PKR', 'USD'), ('PKR', '')):
            with self.subTest(currency=currency, account=account), self.assertRaises(frappe.ValidationError):
                self.check(currency=currency, account=account)
