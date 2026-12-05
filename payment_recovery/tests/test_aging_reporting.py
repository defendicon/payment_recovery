"""Aging totals must exclude stale evidence; legacy APPLY uses coverage guard."""
from datetime import datetime, timedelta
from unittest import TestCase
from unittest.mock import patch

import frappe
from payment_recovery.credit import aging_reporting as reporting
from payment_recovery.credit import aging_register, aging_sync


class AgingReportingTests(TestCase):
    def setUp(self):
        # Frappe precision rounding reads System Settings even in pure helpers.
        rounding = patch.object(frappe, 'get_system_settings', return_value="Banker's Rounding")
        rounding.start()
        self.addCleanup(rounding.stop)
        # Pure aggregation cases supply explicit verified health; native tests
        # exercise the durable database evidence and failure suppression.
        health = patch('payment_recovery.credit.aging_health.annotate',
            side_effect=lambda rows: [dict(row, assessment_health='VERIFIED') for row in rows])
        health.start()
        self.addCleanup(health.stop)

    def test_stale_and_future_evidence_excluded_without_erasing_freshness_warning(self):
        current = datetime(2026, 12, 5, 12)
        def record(customer, age, amount):
            return dict(customer=customer, risk_code='AGING_90_PLUS', severity='High',
                        risk_status='Open', risk_amount=amount,
                        last_detected_on=current-timedelta(minutes=age))
        rows = [record('Synthetic A', 10, 100), record('Synthetic B', 46, 900),
                record('Synthetic C', -1, 800), record('Synthetic A', 45, 75)]
        with patch.object(reporting, 'now_datetime', return_value=current):
            result = reporting.summarize_aging_records(rows)
        self.assertEqual(result['collectible_overdue'], 100)
        self.assertEqual(result['customers_at_risk'], 1)
        self.assertEqual(result['open_conditions'], 2)
        self.assertEqual(result['stored_open_conditions'], 4)
        self.assertEqual(result['stale_conditions'], 2)
        self.assertEqual(result['freshness_status'], 'STALE_RECORDS_PRESENT')
        self.assertEqual(result['severity_counts'], {'High': 2})

    def test_all_stale_is_zero_current_amount_with_stored_evidence_visible(self):
        with patch.object(reporting, 'now_datetime', return_value=datetime(2026, 12, 5, 12)):
            result = reporting.summarize_aging_records([dict(customer='Synthetic',
                risk_status='Open', risk_code='UNALLOCATED_CREDIT', severity='Review',
                risk_amount=100, last_detected_on=None)])
        self.assertEqual(result['unallocated_credit_amount'], 0)
        self.assertEqual(result['open_conditions'], 0)
        self.assertEqual(result['stored_open_conditions'], 1)
        self.assertEqual(result['stale_conditions'], 1)

    def test_legacy_apply_uses_only_guarded_path(self):
        with patch.object(aging_register, 'collect_assessments') as weaker, patch.object(
                aging_sync, 'sync_scheduled_aging', return_value={'status': 'WAITING_FOR_COVERAGE'}) as guarded:
            result = aging_register.sync_aging_risks(dry_run=False)
            self.assertEqual(result['status'], 'WAITING_FOR_COVERAGE')
            guarded.assert_called_once_with(dry_run=False)
            weaker.assert_not_called()

    def test_disabled_preview_override_cannot_apply_through_legacy_path(self):
        with patch.object(aging_sync, 'sync_scheduled_aging') as guarded, patch.object(
                frappe, 'throw', side_effect=frappe.ValidationError):
            with self.assertRaises(frappe.ValidationError):
                aging_register.sync_aging_risks(dry_run=False, preview_disabled=True)
            guarded.assert_not_called()
