"""Private socket-only QA integration checks. Never run against a normal bench site.

Run from the private QA sites directory with the bench's absolute env Python:
  python -m payment_recovery.tests.integration_forecasting
setup_fixture() initializes Frappe if needed and commits synthetic fixtures.
"""
import json
import hashlib
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import frappe

ROOT = Path(os.environ.get('PR_QA_ROOT', Path.cwd().parent)).resolve()
SITES_ROOT = Path(os.environ.get('PR_QA_SITES_PATH', ROOT / 'sites')).resolve()
SITE = os.environ.get('PR_QA_SITE', 'recovery-qa.invalid')


def private_redis_urls():
    """Require exact private socket URLs, with optional explicit isolated DBs.

    Distinct benches must not share Frappe's global asset-manifest cache key.
    Omitting this option retains the original DB0 QA contract.
    """
    roles = ('redis_cache', 'redis_queue', 'redis_socketio')
    databases = json.loads(os.environ.get('PR_QA_REDIS_DATABASES', '{}'))
    if not isinstance(databases, dict) or (databases and set(databases) != set(roles)):
        raise RuntimeError('Specify all three private QA Redis databases')
    if any(type(value) is not int or not 0 <= value <= 15 for value in databases.values()):
        raise RuntimeError('Private QA Redis databases must be integers from 0 through 15')
    socket_url = 'unix://' + str(ROOT / 'redis.sock')
    return {key: socket_url + (f'?db={databases[key]}' if databases else '') for key in roles}


def guard():
    if not SITES_ROOT.is_relative_to(ROOT) or Path.cwd().resolve() != SITES_ROOT:
        raise RuntimeError('Run only from private QA sites directory')
    if Path(SITE).name != SITE or not SITE.endswith('.invalid'):
        raise RuntimeError('Private QA .invalid site name required')
    config = {}
    for path in (SITES_ROOT / 'common_site_config.json', SITES_ROOT / SITE / 'site_config.json'):
        config.update(json.loads(path.read_text()))
    if Path(config.get('db_socket', '')).resolve().parent != ROOT:
        raise RuntimeError('Private QA MariaDB socket required')
    for key, url in private_redis_urls().items():
        if config.get(key) != url:
            raise RuntimeError('Private QA Redis socket required')
    if getattr(frappe.local, 'site', None) and frappe.local.site != SITE:
        raise RuntimeError('Unexpected initialized site')


def setup_fixture():
    """Return committed company/customers/accounts/receivable_account/manager/officer."""
    guard()
    if not getattr(frappe.local, 'site', None):
        frappe.init(site=SITE, sites_path=str(SITES_ROOT))
        frappe.connect()
    if 'payment_recovery' not in frappe.get_installed_apps():
        raise RuntimeError('Payment Recovery installation incomplete')
    frappe.set_user('Administrator')
    if not frappe.db.exists('Warehouse Type', 'Transit'):
        frappe.get_doc(dict(doctype='Warehouse Type', name='Transit')).insert()
    company = 'Recovery Integration QA'
    if not frappe.db.exists('Company', company):
        frappe.get_doc(dict(doctype='Company', company_name=company, abbr='RIQA', country='Pakistan', default_currency='PKR')).insert()
    users = {}
    for label, role in [('manager', 'Payment Recovery Administrator'), ('officer', 'Payment Recovery Officer')]:
        email = f'recovery.qa.{label}@example.invalid'
        roles = [role, 'Accounts User' if label == 'manager' else 'Payment Recovery Master Reader']
        if not frappe.db.exists('User', email):
            frappe.get_doc(dict(doctype='User', email=email, first_name='Recovery QA '+label, enabled=1, send_welcome_email=0, roles=[dict(role=r) for r in roles])).insert()
        else:
            user_doc = frappe.get_doc('User', email)
            user_doc.set('roles', [dict(role=r) for r in roles])
            user_doc.save()
        users[label] = email
    for dt, field, name in [('Customer Group', 'customer_group_name', 'All Customer Groups'), ('Territory', 'territory_name', 'All Territories')]:
        if not frappe.db.exists(dt, name):
            frappe.get_doc(dict(doctype=dt, **{field: name}, is_group=1)).insert()
    if not frappe.db.exists('Customer Group', 'Recovery QA Customers'):
        frappe.get_doc(dict(doctype='Customer Group', customer_group_name='Recovery QA Customers', parent_customer_group='All Customer Groups', is_group=0)).insert()
    customers, accounts = [], []
    for letter in ('A', 'B'):
        label = 'Recovery QA Customer '+letter
        customer = frappe.db.get_value('Customer', {'customer_name': label}, 'name')
        if not customer:
            customer = frappe.get_doc(dict(doctype='Customer', customer_name=label, customer_type='Company', customer_group='Recovery QA Customers', territory='All Territories')).insert().name
        key = company+'::'+customer
        account = frappe.db.get_value('Customer Recovery Account', {'recovery_key': key}, 'name')
        if not account:
            account = frappe.get_doc(dict(doctype='Customer Recovery Account', recovery_key=key, company=company, customer=customer, customer_name=label, assigned_user=users['officer'], outstanding_balance=1000)).insert().name
        customers.append(customer)
        accounts.append(account)
    scope_customers = frappe.get_all('Customer Recovery Account', filters={'company':company}, pluck='customer')
    for user in users.values():
        for allow, value in [('Company', company)] + [('Customer', c) for c in scope_customers]:
            if not frappe.db.exists('User Permission', dict(user=user, allow=allow, for_value=value)):
                frappe.get_doc(dict(doctype='User Permission', user=user, allow=allow, for_value=value, apply_to_all_doctypes=1)).insert()
    receivable = frappe.db.get_value('Account', {'company': company, 'account_type': 'Receivable', 'is_group': 0}, 'name')
    if not receivable:
        raise RuntimeError('Company chart did not create receivable account')
    settings = frappe.get_single('Payment Recovery Settings')
    settings.update(dict(company=company, receivable_account=receivable, enabled=1, enable_forecasting=1, enable_recovery_targets=1, enable_forecast_snapshots=1, enable_forecast_retention=1, forecast_retention_days=365, forecast_horizon=30, forecast_history_days=90, enable_automatic_forecast=1))
    settings.save()
    frappe.db.commit()
    return dict(company=company, customers=customers, scope_customers=scope_customers,
        accounts=accounts, receivable_account=receivable, **users)


def isolated_customer_fixture(fixture):
    """Create rollback-owned customer scope; never change retained financials.

    Caller must own a savepoint/transaction. Exact-total regressions must not
    depend on an otherwise empty shared QA customer after committed race/RQ runs.
    """
    from uuid import uuid4
    guard()
    actor = frappe.session.user
    frappe.set_user('Administrator')
    try:
        result = dict(fixture)
        customers, accounts = [], []
        for letter in ('A', 'B'):
            name = 'Synthetic Isolated '+uuid4().hex[:12]+' '+letter
            customer = frappe.get_doc(dict(doctype='Customer', customer_name=name,
                customer_type='Company', customer_group='Recovery QA Customers',
                territory='All Territories')).insert().name
            account = frappe.get_doc(dict(doctype='Customer Recovery Account',
                company=fixture['company'], customer=customer, customer_name=name,
                recovery_key=fixture['company']+'::'+customer,
                assigned_user=fixture['officer'], outstanding_balance=1000)).insert().name
            customers.append(customer)
            accounts.append(account)
        users = [fixture['manager'], fixture['officer'], 'recovery.qa.http.partial@example.invalid']
        for user in users:
            if not frappe.db.exists('User', user):
                continue
            for customer in customers[:1] if user.endswith('.partial@example.invalid') else customers:
                frappe.get_doc(dict(doctype='User Permission', user=user, allow='Customer',
                    for_value=customer, apply_to_all_doctypes=1)).insert()
            frappe.clear_cache(user=user)
        result.update(customers=customers, accounts=accounts,
                      scope_customers=list(fixture['scope_customers'])+customers)
        return result
    finally:
        frappe.set_user(actor)


class ForecastIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = setup_fixture()

    def setUp(self):
        frappe.set_user(self.fixture['manager'])
        frappe.db.savepoint('integration_case')
        self.fixture = isolated_customer_fixture(type(self).fixture)

    def tearDown(self):
        frappe.db.rollback(save_point='integration_case')
        frappe.set_user('Administrator')

    def target(self, **values):
        doc = dict(doctype='Recovery Target', company=self.fixture['company'], currency='PKR', target_scope='Company', from_date='2026-01-01', to_date='2026-01-31', target_amount=100, target_status='Active')
        doc.update(values)
        return frappe.get_doc(doc).insert()

    def test_01_native_target_crud_and_overlap(self):
        target = self.target()
        target.check_permission('read')
        self.assertIn(target.name, frappe.get_list('Recovery Target', pluck='name'))
        target.target_amount = 120
        target.save()
        self.assertEqual(float(frappe.db.get_value('Recovery Target', target.name, 'target_amount')), 120)
        with self.assertRaises(frappe.ValidationError):
            self.target(from_date='2026-01-31', to_date='2026-02-10')
        with self.assertRaises(frappe.PermissionError):
            frappe.delete_doc('Recovery Target', target.name)

    def test_02_officer_native_denial_and_share(self):
        target = self.target()
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc('Recovery Target', target.name).check_permission('read')
        with self.assertRaises(frappe.PermissionError):
            frappe.get_list('Recovery Target')
        with self.assertRaises(frappe.PermissionError):
            self.target(from_date='2026-03-01', to_date='2026-03-31')
        frappe.set_user('Administrator')
        from frappe import share
        with self.assertRaises(frappe.PermissionError):
            share.add('Recovery Target', target.name, self.fixture['officer'], read=1)

    def test_03_snapshot_service_idempotence_and_immutability(self):
        from payment_recovery.forecasting.snapshots import create_snapshot
        settings = frappe.get_single('Payment Recovery Settings')
        first = create_snapshot(settings, days=7)
        second = create_snapshot(settings, days=7)
        self.assertEqual(second['status'], 'ALREADY_EXISTS')
        self.assertEqual(first['snapshot'], second['snapshot'])
        doc = frappe.get_doc('Recovery Forecast Snapshot', first['snapshot'])
        doc.check_permission('read')
        self.assertIn(doc.name, frappe.get_list(doc.doctype, pluck='name'))
        with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
            doc.save()
        with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
            frappe.delete_doc(doc.doctype, doc.name)

    def historical_snapshot(self, date='2020-01-01'):
        from payment_recovery.forecasting import snapshots
        with patch.object(snapshots, 'today', return_value=date), patch('payment_recovery.forecasting.engine.today', return_value=date):
            return snapshots.create_snapshot(frappe.get_single('Payment Recovery Settings'), days=7)['snapshot']

    def test_04_completed_metrics(self):
        from payment_recovery.forecasting.snapshots import evaluate_snapshot
        name = self.historical_snapshot()
        result = evaluate_snapshot(name)
        self.assertTrue(result['period_completed'])
        self.assertEqual(result['actual'], 0)
        self.assertEqual(result['forecast_error'], -result['projected'])
        self.assertEqual(result['absolute_error'], abs(result['forecast_error']))
        self.assertEqual(result['accounting_writes'], 0)

    @patch('payment_recovery.forecasting.retention.today', return_value='1902-01-01')
    def test_05_retention_atomicity(self, _clock):
        from payment_recovery.forecasting.retention import run_retention
        # This test's clock namespace precedes retained race/job observations;
        # exact one-snapshot atomicity must not depend on an empty shared site.
        name = self.historical_snapshot('1900-01-01')
        count = frappe.db.count('Recovery Forecast Retention Event')
        with patch('payment_recovery.forecasting.retention_audit.record_deletion', side_effect=RuntimeError('injected audit failure')):
            with self.assertRaisesRegex(RuntimeError, 'injected audit failure'):
                run_retention(dry_run=False)
        self.assertTrue(frappe.db.exists('Recovery Forecast Snapshot', name))
        self.assertEqual(frappe.db.count('Recovery Forecast Retention Event'), count)
        result = run_retention(dry_run=False)
        self.assertIn(name, result['deleted_snapshots'])
        self.assertFalse(frappe.db.exists('Recovery Forecast Snapshot', name))
        self.assertEqual(frappe.db.count('Recovery Forecast Retention Event'), count+1)

    def accounting_checksum(self):
        # Guarded synthetic site only; include every stored field, not counts.
        guard()
        rows = {dt: frappe.db.sql(f'SELECT * FROM `tab{dt}` ORDER BY name', as_dict=True)
                for dt in ('Payment Entry', 'GL Entry', 'Payment Ledger Entry')}
        return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()

    def receipt(self, date, amount):
        cash = frappe.db.get_value('Account', dict(company=self.fixture['company'],
            account_type='Cash', is_group=0), 'name')
        self.assertTrue(cash, 'Synthetic chart requires a cash account')
        doc = frappe.get_doc(dict(doctype='Payment Entry', payment_type='Receive',
            company=self.fixture['company'], party_type='Customer', party=self.fixture['customers'][0],
            posting_date=date, paid_from=self.fixture['receivable_account'], paid_to=cash,
            paid_from_account_currency='PKR', paid_to_account_currency='PKR',
            paid_amount=amount, received_amount=amount, source_exchange_rate=1, target_exchange_rate=1,
            cost_center=frappe.db.get_value('Company', self.fixture['company'], 'cost_center'),
            reference_no='SYNTHETIC-QA', reference_date=date))
        doc.insert()
        doc.submit()
        return doc

    def test_06_known_receipts_boundaries_cancellation_and_accounting_checksum(self):
        from frappe.utils import today, add_days
        from payment_recovery.commitments.service import insert_authorized
        from payment_recovery.forecasting import snapshots
        frappe.set_user('Administrator')
        start = add_days(today(), -20)
        end = add_days(start, 6)
        promise = frappe.get_doc(dict(doctype='Customer Payment Commitment',
            recovery_account=self.fixture['accounts'][0], company=self.fixture['company'],
            customer=self.fixture['customers'][0], commitment_date=start,
            promised_date=add_days(start, 2), promised_amount=200, remaining_amount=200,
            commitment_status='Upcoming', commitment_type='One-time',
            commitment_title='Synthetic accuracy fixture', purpose_code='GENERAL_RECOVERY',
            commitment_currency='PKR'))
        insert_authorized(promise)
        with patch.object(snapshots, 'today', return_value=start), patch('payment_recovery.forecasting.engine.today', return_value=start):
            name = snapshots.create_snapshot(frappe.get_single('Payment Recovery Settings'), days=7)['snapshot']
        self.receipt(start, 50)
        last = self.receipt(end, 75)
        self.receipt(add_days(end, 1), 900)  # outside the inclusive window
        before = self.accounting_checksum()
        result = snapshots.evaluate_snapshot(name)
        self.assertEqual(result['projected'], 200)
        self.assertEqual(result['actual'], 125)
        self.assertEqual(result['forecast_error'], -75)
        self.assertEqual(result['absolute_error'], 75)
        self.assertEqual(result['realization_percent'], 62.5)
        # No invoiced receivable exists in this fixture: the live ledger cap is
        # zero despite the synthetic account's cached outstanding and promise.
        self.assertEqual(result['balance_capped_projection'], 0)
        self.assertEqual(result['capped_forecast_error'], 125)
        target=self.target(target_scope='Customer',customer=self.fixture['customers'][0],
            from_date=start,to_date=end,target_amount=200)
        from payment_recovery.forecasting.targets import performance
        settings=frappe.get_single('Payment Recovery Settings')
        report=performance(settings,start,end)
        row=next(row for row in report['targets'] if row['target']==target.name)
        self.assertEqual(report['total_actual_receipts'],125)
        self.assertEqual(row['target_to_date'],200)
        self.assertEqual(row['achievement_percent'],62.5)
        self.assertEqual(row['shortfall_to_date'],75)
        partial=performance(settings,start,add_days(start,2))
        row=next(row for row in partial['targets'] if row['target']==target.name)
        self.assertEqual(row['period_target'],85.71)
        self.assertEqual(row['actual_receipts'],50)
        self.assertEqual(row['shortfall_to_date'],35.71)
        self.assertEqual(self.accounting_checksum(), before)
        last.cancel()  # standard ERPNext cancellation, synthetic site only
        before = self.accounting_checksum()
        self.assertEqual(snapshots.evaluate_snapshot(name)['actual'], 50)
        self.assertEqual(self.accounting_checksum(), before)

    @patch('payment_recovery.forecasting.retention.today', return_value='1905-01-01')
    def test_07_retention_real_cutoff_batch_and_retry(self, _clock):
        from frappe.utils import today, add_days
        from payment_recovery.forecasting import snapshots
        from payment_recovery.forecasting.retention import run_retention
        frappe.set_user('Administrator')
        cutoff = add_days('1905-01-01', -365)
        names = []
        settings = frappe.get_single('Payment Recovery Settings')
        for index in range(101):
            date = add_days(cutoff, -200 + index)
            with patch.object(snapshots,'today',return_value=date), patch('payment_recovery.forecasting.engine.today',return_value=date):
                names.append(snapshots.create_snapshot(settings,days=7)['snapshot'])
        with patch.object(snapshots,'today',return_value=cutoff), patch('payment_recovery.forecasting.engine.today',return_value=cutoff):
            boundary = snapshots.create_snapshot(settings,days=7)['snapshot']
        before = self.accounting_checksum()
        count = frappe.db.count('Recovery Forecast Retention Event')
        first = run_retention(dry_run=False)
        self.assertEqual(first['deleted'],100)
        second = run_retention(dry_run=False)
        self.assertEqual(second['deleted'],1)
        self.assertEqual(set(first['deleted_snapshots']+second['deleted_snapshots']),set(names))
        self.assertEqual(run_retention(dry_run=False)['deleted'],0)
        self.assertTrue(frappe.db.exists('Recovery Forecast Snapshot',boundary))
        self.assertEqual(frappe.db.count('Recovery Forecast Retention Event'),count+101)
        self.assertEqual(self.accounting_checksum(),before)

    @patch('payment_recovery.forecasting.retention.today', return_value='1902-01-01')
    def test_08_retention_real_payload_tampering_fails_atomically(self, _clock):
        from payment_recovery.forecasting.retention import run_retention
        frappe.set_user('Administrator')
        name = self.historical_snapshot('1900-01-01')
        before = frappe.db.count('Recovery Forecast Retention Event')
        # Simulate storage corruption in this guarded synthetic database only.
        # This deliberately bypasses the controller to test integrity detection.
        frappe.db.set_value('Recovery Forecast Snapshot',name,'snapshot_hash','0'*64)
        with self.assertRaises(frappe.ValidationError):
            run_retention(dry_run=False)
        self.assertTrue(frappe.db.exists('Recovery Forecast Snapshot',name))
        self.assertEqual(frappe.db.count('Recovery Forecast Retention Event'),before)

    def test_09_prior_phase_allocation_reversal_and_forecast_compatibility(self):
        """Exercise the existing financial workflow, not privileged fixture inserts."""
        from uuid import uuid4
        from frappe.utils import today, add_days
        from payment_recovery.commitments import service, allocation
        from payment_recovery.forecasting.api import build_forecast
        from payment_recovery.recovery import get_customer_balance

        frappe.set_user('Administrator')
        settings = frappe.get_single('Payment Recovery Settings')
        settings.update(dict(enable_advanced_commitments=1,
            enable_multiple_commitments=1, enable_purpose_matching=1,
            enable_payment_matching=0))
        settings.save()
        cash = frappe.db.get_value('Account', dict(company=self.fixture['company'],
            account_type='Cash', is_group=0), 'name')
        cost_center = frappe.db.get_value('Company', self.fixture['company'], 'cost_center')
        journal = frappe.get_doc(dict(doctype='Journal Entry', company=self.fixture['company'],
            posting_date=today(), voucher_type='Journal Entry',
            user_remark='SYNTHETIC prior-phase compatibility fixture', accounts=[
                dict(account=self.fixture['receivable_account'], party_type='Customer',
                    party=self.fixture['customers'][0], debit_in_account_currency=1000,
                    cost_center=cost_center),
                dict(account=cash, credit_in_account_currency=1000, cost_center=cost_center)]))
        journal.insert()
        journal.submit()
        customer = self.fixture['customers'][0]
        balance = float(get_customer_balance(settings, customer).outstanding)
        self.assertEqual(balance, 1000)
        request = service.validate_request('Synthetic compatibility promise',
            'GENERAL_RECOVERY', 200, today())
        created = service.create_commitment(self.fixture['accounts'][0], request)
        promise = created['commitment']
        with self.assertRaises(frappe.ValidationError):
            service.create_commitment(self.fixture['accounts'][0], request)
        payment = self.receipt(today(), 75)
        before = self.accounting_checksum()
        result = allocation.allocate_payment(payment.name,
            [{'commitment': promise, 'amount': 75}], 'Synthetic compatibility allocation', uuid4().hex)
        self.assertEqual(result['status'], 'SUCCESS')
        doc = frappe.get_doc('Customer Payment Commitment', promise)
        self.assertEqual((float(doc.received_amount), float(doc.remaining_amount)), (75, 125))
        self.assertEqual(doc.commitment_status, 'Partially Paid')
        forecast = build_forecast(settings, days=7, customer=customer)
        self.assertEqual(forecast['summary']['committed'], 125)
        self.assertEqual(forecast['summary']['actual_receipts'], 75)
        self.assertEqual(self.accounting_checksum(), before)
        with self.assertRaises(frappe.ValidationError):
            allocation.allocate_payment(payment.name, [{'commitment': promise, 'amount': 1}],
                'Synthetic duplicate payment allocation', uuid4().hex)
        payment.cancel()
        before = self.accounting_checksum()
        allocation.reconcile_payment(payment.name)
        self.assertEqual(allocation.reconcile_payment(payment.name)['status'], 'NO_ALLOCATIONS')
        doc.reload()
        self.assertEqual((float(doc.received_amount), float(doc.remaining_amount)), (0, 200))
        self.assertEqual(frappe.db.get_value('Recovery Payment Allocation', result['created'][0],
            'allocation_status'), 'Reversed')
        forecast = build_forecast(settings, days=7, customer=customer)
        self.assertEqual(forecast['summary']['committed'], 200)
        self.assertEqual(forecast['summary']['actual_receipts'], 0)
        self.assertEqual(float(get_customer_balance(settings, customer).outstanding), balance)
        self.assertEqual(self.accounting_checksum(), before)


if __name__ == '__main__':
    guard()
    unittest.main(verbosity=2)
