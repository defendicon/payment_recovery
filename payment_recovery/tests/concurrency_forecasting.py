"""Independent-session integration races. Run only on an explicitly isolated site.

Usage from isolated sites directory:
PR_QA_SITE=recovery-qa.invalid /path/to/bench/env/bin/python -m payment_recovery.tests.concurrency_forecasting
"""
import json
from contextlib import ExitStack
import multiprocessing
import os
from pathlib import Path
from queue import Empty
import unittest
import uuid
from unittest.mock import patch


def connect_qa():
    import frappe
    from payment_recovery.tests.integration_forecasting import guard, ROOT, SITES_ROOT
    guard()
    site = os.environ.get('PR_QA_SITE', '')
    if not site.endswith('.invalid'):
        raise RuntimeError('PR_QA_SITE must identify an isolated .invalid site')
    config = json.loads((SITES_ROOT/site/'site_config.json').read_text())
    socket = Path(config.get('db_socket', '')).resolve()
    if socket.parent != ROOT or not socket.is_socket():
        raise RuntimeError('QA requires its own local socket beside sites; TCP/production refused')
    frappe.init(site, sites_path=str(SITES_ROOT))
    frappe.connect()
    frappe.set_user('Administrator')
    return frappe


def writer(operation, values, barrier, results):
    frappe = connect_qa()
    clock = ExitStack()
    try:
        if values.get('date'):
            # A unique synthetic clock date makes creation races repeatable
            # without deleting immutable snapshots from previous runs.
            clock.enter_context(patch('payment_recovery.forecasting.snapshots.today',return_value=values['date']))
            clock.enter_context(patch('payment_recovery.forecasting.engine.today',return_value=values['date']))
        barrier.wait(timeout=30)
        # The process owns the full transaction. A savepoint cannot refresh
        # MariaDB's stale snapshot. Rebuild documents/settings after rollback.
        conflicts = 0
        for attempt in range(4):
            try:
                if operation == 'target':
                    doc=frappe.get_doc(dict(values)).insert()
                    result={'status':'CREATED','name':doc.name}
                elif operation == 'update_target':
                    doc=frappe.get_doc('Recovery Target',values['name'])
                    doc.update(values['changes'])
                    doc.save()
                    result={'status':'UPDATED','name':doc.name}
                elif operation == 'snapshot':
                    from payment_recovery.forecasting.snapshots import create_snapshot
                    from payment_recovery.recovery import get_settings
                    result=create_snapshot(get_settings(),days=values['days'])
                elif operation == 'assignment':
                    from payment_recovery.assignment import assign_customers
                    preview = assign_customers([values['account']], values['officer'], 'Synthetic assignment race', dry_run=True)
                    result = assign_customers([values['account']], values['officer'], 'Synthetic assignment race',
                        dry_run=False, expected_versions=preview['versions'])
                    result['status'] = 'SUCCESS'
                elif operation == 'scheduled':
                    from payment_recovery.forecasting.scheduler import scheduled_forecast_cycle
                    result=scheduled_forecast_cycle()
                elif operation == 'baseline':
                    from payment_recovery.forecasting.baseline import establish_assignment_baseline
                    result=establish_assignment_baseline(dry_run=False)
                else:
                    raise ValueError('Unknown race operation')
                frappe.db.commit()
                result['transaction_conflicts'] = conflicts
                results.put(result)
                break
            except (frappe.QueryDeadlockError, frappe.QueryTimeoutError,
                    frappe.RetryBackgroundJobError):
                frappe.db.rollback()
                conflicts += 1
                if attempt == 3:
                    raise
    except Exception as exc:
        frappe.db.rollback()
        results.put({'status':'ERROR','error_type':type(exc).__name__,'error':str(exc),
                     'transaction_conflicts': locals().get('conflicts', 0)})
    finally:
        clock.close()
        frappe.destroy()


def race(operations):
    context=multiprocessing.get_context('spawn')
    barrier=context.Barrier(len(operations))
    results=context.Queue()
    workers=[context.Process(target=writer,args=(op,values,barrier,results)) for op,values in operations]
    for process in workers:process.start()
    output=[]
    try:
        for _ in workers:output.append(results.get(timeout=60))
    except Empty:
        raise AssertionError('Concurrent writer timed out')
    finally:
        for process in workers:
            process.join(timeout=5)
            if process.is_alive():
                process.terminate();process.join(timeout=5)
        results.close()
    return output


class ForecastConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.frappe=connect_qa()
        self.company=self.frappe.db.get_single_value('Payment Recovery Settings','company')
        if not self.company:raise RuntimeError('Provision synthetic fixtures first')
        self.frappe.db.rollback()

    def tearDown(self):
        self.frappe.db.rollback();self.frappe.destroy()

    def target(self,start,end):
        return dict(doctype='Recovery Target',company=self.company,target_scope='Company',
            from_date=start,to_date=end,target_amount=1000,target_status='Active',
            remarks='Synthetic independent-session race')

    def new_assignment_account(self):
        f = self.frappe
        customer = f.get_doc(dict(doctype='Customer', customer_name='Synthetic Race '+uuid.uuid4().hex[:12],
            customer_type='Company', customer_group='Recovery QA Customers', territory='All Territories')).insert().name
        officer = 'recovery.qa.officer@example.invalid'
        account = f.get_doc(dict(doctype='Customer Recovery Account', company=self.company, customer=customer,
            recovery_key=self.company+'::'+customer, assigned_user=officer, outstanding_balance=1000)).insert()
        # Every named fixture user except the intentionally partial one retains
        # full synthetic-company customer scope as the concurrency dataset grows.
        users = f.get_all('User', filters={'name':['like','recovery.qa.%@example.invalid']}, pluck='name')
        for user in users:
            if user == 'recovery.qa.http.partial@example.invalid':
                continue
            f.get_doc(dict(doctype='User Permission',user=user,allow='Customer',for_value=customer,
                apply_to_all_doctypes=1)).insert()
        f.db.commit()
        return account.name

    def test_baseline_racing_reassignment_keeps_continuous_history(self):
        name = self.new_assignment_account()
        officer = 'recovery.qa.http.supervisor@example.invalid'
        if not self.frappe.db.exists('User', officer):
            # Use the existing named recovery administrator, which has the
            # operation capability and native Accounts User master reads.
            officer = 'recovery.qa.manager@example.invalid'
        self.frappe.db.rollback()
        result = race([('baseline',{}), ('assignment',{'account':name,'officer':officer})])
        self.assertTrue(all(row['status']=='SUCCESS' for row in result),result)
        self.frappe.db.rollback()
        account = self.frappe.get_doc('Customer Recovery Account',name)
        self.assertEqual(account.assigned_user,officer)
        from payment_recovery.forecasting.attribution import load_history, resolve_officer, AMBIGUOUS, UNKNOWN
        from frappe.utils import today, add_days
        settings = self.frappe.get_single('Payment Recovery Settings')
        history = load_history(settings,[account])
        self.assertIn(len(history[name]),(1,2))
        self.assertEqual(resolve_officer(account,today(),history),AMBIGUOUS)
        self.assertEqual(resolve_officer(account,add_days(today(),1),history),officer)
        self.assertEqual(resolve_officer(account,add_days(today(),-1),history),UNKNOWN)

    def test_overlapping_target_writers_exactly_one_succeeds(self):
        # Distinct scopes via dates support repeated runs without deleting audits.
        year=2100+int(uuid.uuid4().hex[:4],16)%5000
        values=self.target(f'{year}-01-01',f'{year}-01-31')
        result=race([('target',values),('target',values)])
        self.assertEqual(sorted(row['status'] for row in result),['CREATED','ERROR'],result)
        failure=next(row for row in result if row['status']=='ERROR')
        self.assertIn('overlapping active target',failure['error'])
        self.frappe.db.rollback()
        self.assertEqual(self.frappe.db.count('Recovery Target',dict(company=self.company,
            from_date=values['from_date'],to_date=values['to_date'],target_status='Active')),1)

    def test_adjacent_target_writers_both_succeed(self):
        year=2100+int(uuid.uuid4().hex[:4],16)%5000
        result=race([('target',self.target(f'{year}-02-01',f'{year}-02-14')),
                     ('target',self.target(f'{year}-02-15',f'{year}-02-28'))])
        self.assertEqual([row['status'] for row in result],['CREATED','CREATED'],result)

    def test_reactivation_race_preserves_single_active_target(self):
        year = 2100 + int(uuid.uuid4().hex[:4], 16) % 5000
        values = self.target(f'{year}-04-01', f'{year}-04-30')
        values['target_status'] = 'Inactive'
        names = [self.frappe.get_doc(dict(values)).insert().name for _ in range(2)]
        self.frappe.db.commit()
        result = race([('update_target', {'name': name, 'changes': {'target_status': 'Active'}})
                       for name in names])
        self.assertEqual(sorted(row['status'] for row in result), ['ERROR', 'UPDATED'], result)
        self.assertIn('overlapping active target', next(row['error'] for row in result if row['status'] == 'ERROR'))
        self.frappe.db.rollback()
        self.assertEqual(self.frappe.db.count('Recovery Target', {'name': ['in', names], 'target_status': 'Active'}), 1)

    def test_nonoverlapping_updates_both_commit(self):
        year = 2100 + int(uuid.uuid4().hex[:4], 16) % 5000
        names = [self.frappe.get_doc(self.target(f'{year}-05-01', f'{year}-05-14')).insert().name,
                 self.frappe.get_doc(self.target(f'{year}-05-15', f'{year}-05-28')).insert().name]
        self.frappe.db.commit()
        result = race([('update_target', {'name': name, 'changes': {'target_amount': 1200}})
                       for name in names])
        self.assertEqual([row['status'] for row in result], ['UPDATED', 'UPDATED'], result)
        self.frappe.db.rollback()
        for name in names:
            self.assertEqual(float(self.frappe.db.get_value('Recovery Target', name, 'target_amount')), 1200)

    def test_manual_snapshot_writers_return_same_immutable_record(self):
        values={'days':17,'date':self.unused_snapshot_date()}
        result=race([('snapshot',values),('snapshot',values)])
        self.assertTrue(all(row['status'] in ('CREATED','ALREADY_EXISTS') for row in result),result)
        self.assertEqual(len({row['snapshot'] for row in result}),1,result)
        self.assertEqual(sum(row['status']=='CREATED' for row in result),1)

    def unused_snapshot_date(self):
        from frappe.utils import add_days
        date=f'{2100+int(uuid.uuid4().hex[:4],16)%5000}-07-01'
        while self.frappe.db.exists('Recovery Forecast Snapshot',{'company':self.company,'forecast_date':date}):
            date=add_days(date,1)
        self.frappe.db.rollback()
        return date

    def test_manual_and_scheduler_return_same_record(self):
        horizon=self.frappe.db.get_single_value('Payment Recovery Settings','forecast_horizon')
        date=self.unused_snapshot_date()
        result=race([('snapshot',{'days':horizon,'date':date}),('scheduled',{'date':date})])
        self.assertTrue(all(row['status'] in ('CREATED','ALREADY_EXISTS') for row in result),result)
        self.assertEqual(len({row['snapshot'] for row in result}),1,result)
        self.assertEqual(sum(row['status']=='CREATED' for row in result),1)

    def test_parallel_baselines_do_not_duplicate_history(self):
        self.new_assignment_account()
        from payment_recovery.forecasting.baseline import establish_assignment_baseline
        preview=establish_assignment_baseline(dry_run=True)
        before=self.frappe.db.count('Recovery Assignment Log')
        self.frappe.db.rollback()
        result=race([('baseline',{}),('baseline',{})])
        self.assertTrue(all(row['status']=='SUCCESS' for row in result),result)
        self.assertEqual(sum(row['created'] for row in result),preview['eligible'],result)
        self.frappe.db.rollback()
        self.assertEqual(self.frappe.db.count('Recovery Assignment Log')-before,preview['eligible'])


if __name__=='__main__':unittest.main(verbosity=2)
