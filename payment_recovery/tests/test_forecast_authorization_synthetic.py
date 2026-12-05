"""Database-free authorization/evaluation regressions. Run with unittest discovery."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest
from decimal import Decimal
from unittest.mock import Mock, patch
from datetime import date


class Row(dict):
    __getattr__ = dict.get
    __setattr__ = dict.__setitem__

    def is_new(self):
        return not self.get('name')


class ForecastAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.frappe = types.ModuleType('frappe')
        self.frappe.PermissionError = PermissionError
        self.frappe.session = Row(user='manager@example.test')
        self.frappe.throw = Mock(side_effect=lambda message, exc=ValueError: self.raise_error(exc, message))
        self.frappe.whitelist = lambda **kw: lambda fn: fn
        self.frappe.db = Row(get_single_value=Mock(return_value='Example Co'), escape=repr)
        self.frappe.has_permission = Mock(return_value=True)
        self.frappe.get_all = Mock(return_value=[Row(name='ACC-1', customer='C-1')])
        self.frappe.get_doc = Mock()
        self.frappe.get_list = Mock(return_value=[])
        self.can = Mock(return_value=True)
        self.allowed = Mock(return_value=['ACC-1'])
        self.shared = Mock(return_value=[])
        self.receipts = Mock(return_value=[{'amount': 60}, {'amount': 30}])
        self.permitted = Mock(return_value=[Row(customer='C-1')])
        self.settings = Row(company='Example Co', enable_forecast_snapshots=1)
        def module(name, **values):
            result = types.ModuleType(name)
            result.__dict__.update(values)
            return result
        modules = {
            'frappe': self.frappe,
            'frappe.share': module('frappe.share', get_shared=self.shared),
            'frappe.utils': module('frappe.utils', today=lambda: '2026-02-01', now_datetime=Mock(), getdate=lambda v: date.fromisoformat(str(v))),
            'payment_recovery.security.policies': module('policies', can=self.can),
            'payment_recovery.configuration.scope': module('scope', company_endpoint=lambda **kw: lambda fn: fn, permitted_companies=lambda user, capability: (
                ['Example Co'] if self.can(capability, user) and self.frappe.has_permission('Company', 'read',
                    doc='Example Co', user=user, ignore_share_permissions=True) else [])),
            'payment_recovery.configuration.registry': module('registry', default_company=lambda: 'Example Co'),
            'payment_recovery.configuration.context': module('context', current_company=lambda: None),
            'payment_recovery.security.document_access': module('document_access', allowed_accounts=self.allowed),
            'payment_recovery.recovery': module('recovery', get_settings=lambda: self.settings),
            'payment_recovery.forecasting.api': module('api', build_forecast=Mock()),
            'payment_recovery.forecasting.engine': module('engine', actual_receipts=self.receipts, permitted_accounts=self.permitted, money=lambda v: Decimal(str(v)), ZERO=Decimal(0)),
            'payment_recovery.forecasting.targets': module('targets', management_access=Mock()),
        }
        self.modules = patch.dict(sys.modules, modules)
        self.modules.start()
        self.addCleanup(self.modules.stop)
        root = Path(__file__).resolve().parents[1] / 'forecasting'
        def load(name):
            full = 'payment_recovery.forecasting.' + name
            spec = importlib.util.spec_from_file_location(full, root / (name + '.py'))
            loaded = importlib.util.module_from_spec(spec)
            sys.modules[full] = loaded
            spec.loader.exec_module(loaded)
            return loaded
        self.access = load('access')
        self.snapshots = load('snapshots')
        self.frappe.get_all.side_effect = lambda *a, **kw: ['ACC-1'] if kw.get('pluck') == 'name' else [Row(name='ACC-1', customer='C-1')]
        self.doc = Row(doctype=self.access.SNAPSHOT, name='SNAP-1', company='Example Co', currency='USD', from_date='2026-01-01', to_date='2026-01-31', customer_count=1, committed_amount=100, scheduled_amount=0, estimated_amount=20, projected_amount=120, overdue_amount=0, check_permission=Mock())
        self.payload = dict(schema_version=1, company='Example Co', currency='USD', from_date='2026-01-01', to_date='2026-01-31', customer_scope=[dict(customer='C-1', recovery_account='ACC-1')], summary=dict(committed=100, scheduled=0, behavioral_estimate=20, combined_projection=120, overdue_backlog=0), daily=[], forecast=[dict(customer='C-1', recovery_account='ACC-1')], overdue=[], behavioral=dict(customers=[]), reconciliation=dict(customers=[dict(customer='C-1')], balance_capped_projection=80))

    @staticmethod
    def raise_error(exc, message):
        raise exc(message)

    def encode(self):
        self.doc.snapshot_payload = json.dumps(self.payload)
        self.doc.snapshot_hash = self.snapshots.fingerprint(self.doc.snapshot_payload)

    def test_snapshot_direct_and_list_company_policy_without_history_loads(self):
        self.assertIs(self.access.snapshot_permission(self.doc), True)
        self.assertEqual(self.access.snapshot_query(), "`tabRecovery Forecast Snapshot`.company = 'Example Co'")
        self.frappe.get_doc.assert_not_called()
        for call in self.frappe.get_all.call_args_list:
            self.assertEqual(call.args[0], 'Customer Recovery Account')

    def test_partial_scope_denies_direct_and_list(self):
        self.allowed.return_value = []
        for action in (lambda: self.access.snapshot_permission(self.doc), self.access.snapshot_query):
            with self.assertRaises(PermissionError):
                action()

    def test_account_identity_not_duplicate_customer_controls_full_scope(self):
        self.frappe.get_all.side_effect = None
        self.frappe.get_all.return_value = ['ACC-1', 'ACC-2']
        self.assertFalse(self.access.full_company_scope('manager', 'Example Co'))

    def test_empty_portfolio_requires_company_capability(self):
        self.can.side_effect = lambda capability, user: capability != 'view_company_customers'
        self.assertFalse(self.access.full_company_scope('manager', 'Example Co'))

    def test_cross_company_and_capability_denial_raise(self):
        self.doc.company = 'Other Co'
        with self.assertRaises(PermissionError):
            self.access.snapshot_permission(self.doc)
        self.doc.company = 'Example Co'
        self.can.return_value = False
        with self.assertRaises(PermissionError):
            self.access.snapshot_query()

    def test_native_role_permission_cannot_be_granted_by_share(self):
        self.frappe.has_permission.return_value = False
        with self.assertRaises(PermissionError):
            self.access.snapshot_permission(self.doc)

    def test_legacy_shares_block_all_three_query_hooks(self):
        self.shared.return_value = ['OLD-SHARE']
        for query in (self.access.snapshot_query, self.access.target_query, self.access.retention_event_query):
            with self.assertRaises(PermissionError):
                query()
        for dt, permission in ((self.access.SNAPSHOT, self.access.snapshot_permission),
                               (self.access.RETENTION_EVENT, self.access.retention_event_permission)):
            self.doc.doctype = dt
            with self.assertRaises(PermissionError):
                permission(self.doc)
        self.assertTrue(all(call.kwargs['limit'] == 1 for call in self.shared.call_args_list))

    def test_retention_event_has_no_payload_requirement(self):
        self.doc.doctype = self.access.RETENTION_EVENT
        self.assertIs(self.access.retention_event_permission(self.doc), True)
        self.assertIn('tabRecovery Forecast Retention Event', self.access.retention_event_query())
        with self.assertRaises(PermissionError):
            self.access.retention_event_permission(self.doc, ptype='write')

    def test_share_and_snapshot_mutation_denied(self):
        for dt in (self.access.TARGET, self.access.SNAPSHOT, self.access.RETENTION_EVENT):
            with self.assertRaises(PermissionError):
                self.access.prevent_forecast_share(Row(share_doctype=dt))
        for action in ('create', 'write', 'delete', 'share', 'export', 'print'):
            with self.assertRaises(PermissionError):
                self.access.snapshot_permission(self.doc, ptype=action)

    def test_unsaved_target_create_allowed_but_read_and_populated_scope_checked(self):
        target = Row(doctype=self.access.TARGET)
        self.assertIs(self.access.target_permission(target, ptype='create'), True)
        target.target_scope = 'Company'
        self.assertIs(self.access.target_permission(target, ptype='create'), True)
        with self.assertRaises(PermissionError):
            self.access.target_permission(target, ptype='read')
        target.update(company='Other Co', target_scope='Company')
        with self.assertRaises(PermissionError):
            self.access.target_permission(target, ptype='create')

    def test_valid_payload(self):
        self.encode()
        self.assertEqual(self.snapshots.verify_snapshot(self.doc), self.payload)

    def test_nested_scope_rejects_undeclared_customer_account_and_company(self):
        for rogue in ({'customer': 'C-2'}, {'recovery_account': 'ACC-2'}, {'company': 'Other Co'}, {'customer': []}, {'recovery_account': {}}):
            with self.subTest(rogue=rogue):
                self.payload['extension'] = {'nested': [rogue]}
                self.encode()
                with self.assertRaises(ValueError):
                    self.snapshots.verify_snapshot(self.doc)

    def test_crossed_customer_account_binding(self):
        self.payload['customer_scope'].append(dict(customer='C-2', recovery_account='ACC-2'))
        self.doc.customer_count = 2
        self.frappe.get_all.side_effect = None
        self.frappe.get_all.return_value = [Row(name='ACC-1', customer='C-1'), Row(name='ACC-2', customer='C-2')]
        self.payload['forecast'][0]['recovery_account'] = 'ACC-2'
        self.encode()
        with self.assertRaises(ValueError):
            self.snapshots.verify_snapshot(self.doc)

    def test_duplicates_counts_live_binding_and_structures(self):
        original = copy.deepcopy(self.payload)
        for change in ('duplicate', 'count', 'binding', 'rows', 'schema'):
            self.payload = copy.deepcopy(original)
            self.doc.customer_count = 1
            if change == 'duplicate':
                self.payload['customer_scope'] *= 2
            elif change == 'count':
                self.doc.customer_count = 0
            elif change == 'binding':
                self.payload['customer_scope'][0]['recovery_account'] = 'ACC-2'
            elif change == 'rows':
                self.payload['behavioral']['customers'] = {}
            else:
                self.payload['schema_version'] = 2
            self.encode()
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.snapshots.verify_snapshot(self.doc)

    def test_malformed_payload_and_missing_identities(self):
        original = copy.deepcopy(self.payload)
        for field in ('customer', 'recovery_account'):
            self.payload = copy.deepcopy(original)
            self.payload['forecast'][0].pop(field)
            self.encode()
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.snapshots.verify_snapshot(self.doc)
        for encoded in ('null', '[]', '{invalid'):
            self.doc.snapshot_payload = encoded
            self.doc.snapshot_hash = self.snapshots.fingerprint(encoded)
            with self.subTest(encoded=encoded), self.assertRaises(ValueError):
                self.snapshots.verify_snapshot(self.doc)

    def test_payload_bindings_use_single_company_filtered_lookup(self):
        self.encode()
        self.snapshots.verify_snapshot(self.doc)
        self.frappe.get_all.assert_called_once()
        self.assertEqual(self.frappe.get_all.call_args.kwargs['filters'],
                         {'company': 'Example Co', 'name': ['in', ['ACC-1']]})

    def test_malformed_evaluation_never_reads_receipts(self):
        self.payload['forecast'][0]['customer'] = 'FOREIGN'
        with self.assertRaises(ValueError):
            self.evaluate()
        self.receipts.assert_not_called()

    def test_hash_and_metadata(self):
        self.encode()
        self.doc.snapshot_hash = 'bad'
        with self.assertRaises(ValueError):
            self.snapshots.verify_snapshot(self.doc)
        self.encode()
        self.doc.currency = 'EUR'
        with self.assertRaises(ValueError):
            self.snapshots.verify_snapshot(self.doc)

    def evaluate(self):
        self.encode()
        self.frappe.get_doc.return_value = self.doc
        return self.snapshots.evaluate_snapshot(self.doc.name)

    def test_completed_evaluation_known_actual_gross_capped_errors(self):
        result = self.evaluate()
        expected = dict(actual=90, projected=120, balance_capped_projection=80, forecast_error=-30, absolute_error=30, capped_forecast_error=10, realization_percent=75, period_completed=True, accounting_writes=0)
        for key, value in expected.items():
            self.assertEqual(result[key], value, key)
        self.receipts.assert_called_once_with(self.settings, ['C-1'], date(2026, 1, 1), date(2026, 1, 31))
        self.doc.check_permission.assert_called_once_with('read')

    def test_partial_period_including_end_day_has_no_errors(self):
        for current in ('2026-01-15', '2026-01-31'):
            with patch.object(self.snapshots, 'today', return_value=current):
                result = self.evaluate()
            self.assertFalse(result['period_completed'])
            for key in ('forecast_error', 'absolute_error', 'capped_forecast_error'):
                self.assertIsNone(result[key])
            self.assertEqual(result['actual'], 90)

    def test_zero_projection(self):
        self.doc.projected_amount = 0
        self.payload['summary']['combined_projection'] = 0
        self.payload['reconciliation']['balance_capped_projection'] = 0
        result = self.evaluate()
        self.assertIsNone(result['realization_percent'])
        self.assertEqual(result['forecast_error'], 90)
        self.assertEqual(result['capped_forecast_error'], 90)

    def test_old_payload_without_capped_projection(self):
        self.payload.pop('reconciliation')
        result = self.evaluate()
        self.assertIsNone(result['balance_capped_projection'])
        self.assertIsNone(result['capped_forecast_error'])
        self.assertEqual(result['forecast_error'], -30)

    def test_evaluation_revocation_prevents_receipt_reads(self):
        self.allowed.return_value = []
        with self.assertRaises(PermissionError):
            self.evaluate()
        self.receipts.assert_not_called()


if __name__ == '__main__':
    unittest.main()
