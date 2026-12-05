"""Financial decisions without framework/database dependencies."""
from decimal import Decimal
import unittest

from payment_recovery.enforcement import policy


class EnforcementPolicyTests(unittest.TestCase):
    def test_native_basis_does_not_double_count_linked_delivery_and_invoice(self):
        ledger = [dict(debit=125, credit=25)]
        orders = [dict(base_grand_total=200, per_billed=50)]
        deliveries = [dict(name='standalone', amount=80, base_net_total=100, base_grand_total=110)]
        billed = [dict(dn_detail='standalone', amount=30), dict(dn_detail='standalone', amount=10)]
        self.assertEqual(policy.exposure(ledger, orders, deliveries, billed), dict(
            financial_outstanding=Decimal(100), sales_order_exposure=Decimal(100),
            delivery_exposure=Decimal(44), total_credit_exposure=Decimal(244)))
        self.assertEqual(policy.exposure(ledger, orders, deliveries,
            [dict(dn_detail='standalone', amount=80)])['delivery_exposure'], 0)

    def test_advances_negative_ledger_and_rounding_match_native_net_basis(self):
        row = policy.exposure([dict(debit=0, credit=25)],
            [dict(base_grand_total='10.01', per_billed='33.33')], [], [])
        self.assertEqual(row['total_credit_exposure'], Decimal('-18.33'))
        self.assertEqual(policy.exposure([], [], [dict(name='zero', amount=10,
            base_net_total=0, base_grand_total=0)], [])['total_credit_exposure'], 0)

    def test_off_warning_block_and_strict_threshold_boundaries(self):
        facts = dict(credit_hold=True, total_credit_exposure=100, effective_approved_limit=100,
                     overdue_receivable=50, broken_promise_amount=20, risk_score=40)
        flags = dict(check_hold=True, check_limit=True, overdue_threshold=50,
                     broken_threshold=20, risk_threshold=40)
        self.assertEqual(policy.decide('OFF', facts, **flags)['outcome'], 'ALLOW')
        self.assertEqual(policy.decide('Warning', facts, **flags),
            dict(mode='Warning', outcome='WARN', reasons=['CREDIT_HOLD']))
        facts.update(total_credit_exposure='100.01', overdue_receivable=51,
                     broken_promise_amount=21, risk_score=41)
        self.assertEqual(policy.decide('Block', facts, **flags)['reasons'],
            ['CREDIT_HOLD','APPROVED_LIMIT_EXCEEDED','OVERDUE_RECEIVABLE','BROKEN_PROMISE','RISK_THRESHOLD'])

    def test_missing_limit_is_explicit_and_never_silently_becomes_zero(self):
        facts = dict(total_credit_exposure=100, effective_approved_limit=None)
        self.assertEqual(policy.decide('Block', facts, check_limit=True)['outcome'], 'ALLOW')
        self.assertEqual(policy.decide('Block', facts, require_limit=True)['reasons'], ['NO_APPROVED_LIMIT'])
        facts['effective_approved_limit'] = 0
        self.assertEqual(policy.decide('Block', facts, check_limit=True)['outcome'], 'BLOCK')

    def test_invalid_values_and_percentages_fail_closed(self):
        for bad in ('NaN', 'Infinity', {}, True, '1000000000000001'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                policy.number(bad)
        with self.assertRaises(ValueError):
            policy.decide('client-bypass', {})
        with self.assertRaises(ValueError):
            policy.exposure([], [dict(base_grand_total=10, per_billed=-1)], [], [])
