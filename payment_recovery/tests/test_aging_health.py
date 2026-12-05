"""Health evidence ordering and freshness must fail closed without site writes."""
from contextlib import ExitStack
from datetime import datetime, timedelta
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch

import frappe
from payment_recovery.credit import aging_health, scheduler


class AgingHealthTests(TestCase):
    def test_missing_failed_or_previous_run_health_never_verifies_current_risk(self):
        current = datetime(2026, 12, 5, 12)
        row = dict(company='Synthetic A', customer='Synthetic Customer', last_detected_on=current)
        company = frappe._dict(name=aging_health.identity(row['company']),
            assessment_status='COMPLETED', assessed_on=current, verified_on=None,
            company=row['company'], customer=None, assessment_scope='Company')
        customer = frappe._dict(name=aging_health.identity(row['company'], row['customer']),
            assessment_status='VERIFIED', assessed_on=current, verified_on=current,
            company=row['company'], customer=row['customer'], assessment_scope='Customer')
        db = Mock()
        db.table_exists.return_value = True
        cases = [([], False), ([company], False), ([company, customer], True),
                 ([company, frappe._dict(customer, assessment_status='FAILED')], False),
                 ([frappe._dict(company, assessment_status='FAILED'), customer], False),
                 ([frappe._dict(company, assessed_on=current+timedelta(seconds=1)), customer], False),
                 ([company, frappe._dict(customer, company='Other Synthetic Company')], False),
                 ([frappe._dict(company, customer=row['customer']), customer], False)]
        with patch.object(frappe, 'db', db):
            for health, expected in cases:
                with self.subTest(health=health), patch.object(frappe, 'get_all', return_value=health):
                    result = aging_health.annotate([row])
                    self.assertEqual(result[0]['assessment_health'] == 'VERIFIED', expected)
                    self.assertNotIn('assessment_health', row)
            db.table_exists.return_value = False
            with patch.object(frappe, 'get_all') as query:
                self.assertEqual(aging_health.annotate([row])[0]['assessment_health'], 'UNVERIFIED')
                query.assert_not_called()

    def test_failed_stage_rolls_back_before_health_commit_and_alerts(self):
        events = []
        settings = frappe._dict(company='Synthetic A', enable_credit_automation=1,
            enable_credit_risk_register=1, enable_aging_risk=1,
            enable_credit_notifications=1, enable_credit_todo=0)
        with ExitStack() as stack:
            stack.enter_context(patch.object(frappe, 'session', frappe._dict(user='Administrator')))
            stack.enter_context(patch.object(frappe, 'set_user',
                side_effect=lambda user: setattr(frappe.session, 'user', user)))
            stack.enter_context(patch.object(frappe, 'cache', MagicMock()))
            db = stack.enter_context(patch.object(frappe, 'db', Mock()))
            db.commit.side_effect = lambda: events.append('commit')
            db.rollback.side_effect = lambda: events.append('rollback')
            stack.enter_context(patch.object(frappe, 'logger', Mock()))
            stack.enter_context(patch('frappe.utils.now_datetime', return_value=datetime(2026, 12, 5, 12)))
            stack.enter_context(patch.object(scheduler, 'get_settings', return_value=settings))
            stack.enter_context(patch.object(scheduler, 'get_management_recipient', return_value='synthetic@example.invalid'))
            stack.enter_context(patch.object(scheduler, 'can', return_value=True))
            def register(**kwargs):
                events.append('register')
                return {'status': 'SUCCESS'}
            def failing(**kwargs):
                events.append('aging')
                raise RuntimeError('Private body must never enter health evidence')
            def alerts(**kwargs):
                events.append('alerts')
                return {'status': 'SUCCESS'}
            stack.enter_context(patch.object(scheduler, 'sync_risk_register', side_effect=register))
            stack.enter_context(patch.object(scheduler, 'sync_scheduled_aging', side_effect=failing))
            stack.enter_context(patch.object(scheduler, 'run_credit_alerts', side_effect=alerts))
            health = stack.enter_context(patch.object(aging_health, 'record', side_effect=lambda *a, **k: events.append('health')))
            result = scheduler.run_credit_cycle(dry_run=False)
            self.assertEqual(result['status'], 'PARTIAL_FAILURE')
            self.assertEqual(result['aging'], {'status': 'FAILED', 'error_type': 'RuntimeError'})
            self.assertEqual(events, ['register', 'commit', 'aging', 'rollback', 'health', 'commit', 'alerts', 'commit'])
            self.assertEqual(health.call_args.kwargs, {'error_type': 'RuntimeError'})
            self.assertEqual(health.call_args.args[:3], ('Synthetic A', None, 'FAILED'))
            self.assertNotIn('Private', str(health.call_args))
            self.assertEqual(frappe.session.user, 'Administrator')

    def test_unverified_aging_never_closes_management_task_as_settled(self):
        from payment_recovery.credit import alerts
        payload = dict(company='Synthetic A', recipient='synthetic@example.invalid',
            actionable_customers=0, aging_summary=dict(stored_open_conditions=1, open_conditions=0))
        with patch.object(alerts, 'get_open_tasks', return_value=[frappe._dict(name='synthetic-task')]), patch.object(
                frappe, 'db', Mock()) as db:
            self.assertEqual(alerts.sync_credit_todo(payload, dry_run=False), 'ASSESSMENT REVIEW REQUIRED')
            self.assertEqual(alerts.send_credit_notification(payload, dry_run=False), 'ASSESSMENT REVIEW REQUIRED')
            db.set_value.assert_not_called()
            db.exists.assert_not_called()

    def test_source_before_schema_never_writes_risks_or_health(self):
        from payment_recovery.credit import aging_sync
        settings = frappe._dict(company='Synthetic A', enable_credit_automation=1,
                                enable_credit_risk_register=1)
        with ExitStack() as stack:
            stack.enter_context(patch.object(frappe, 'session', frappe._dict(user='synthetic@example.invalid')))
            db = stack.enter_context(patch.object(frappe, 'db', Mock()))
            db.table_exists.return_value = False
            stack.enter_context(patch.object(frappe, 'has_permission', return_value=True))
            customers = stack.enter_context(patch.object(frappe, 'get_list'))
            write = stack.enter_context(patch.object(aging_health, 'record'))
            stack.enter_context(patch.object(aging_sync, 'check_credit_access', return_value=settings))
            stack.enter_context(patch.object(aging_sync, 'require'))
            stack.enter_context(patch.object(aging_sync, 'get_management_recipient', return_value='synthetic@example.invalid'))
            stack.enter_context(patch.object(aging_sync.aging_risk, 'get_config', return_value={'enabled': True}))
            result = aging_sync.sync_scheduled_aging(dry_run=False)
            self.assertEqual(result['status'], 'SCHEMA_NOT_READY')
            self.assertEqual(result['applied_actions'], 0)
            customers.assert_not_called()
            write.assert_not_called()
            db.sql.assert_not_called()
            db.commit.assert_not_called()

    def test_health_identity_uses_structured_company_customer_pair(self):
        self.assertNotEqual(aging_health.identity('Synthetic\0A', 'Customer'),
                            aging_health.identity('Synthetic', 'A\0Customer'))
        self.assertNotEqual(aging_health.identity('Synthetic', None),
                            aging_health.identity('Synthetic', 'Customer'))
