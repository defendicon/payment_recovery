"""Independent configuration transactions, isolated synthetic socket site only.

No default-company change is committed. Synthetic additional-company registrations
are retained; tests never delete configuration or touch accounting records.
"""
import hashlib
import json
import multiprocessing
from queue import Empty
import unittest
import uuid

from payment_recovery.tests.concurrency_forecasting import connect_qa


def writer(operation, values, results, barrier=None, ready=None, committed=None):
    f = connect_qa()
    try:
        from payment_recovery.configuration.registry import COMPANY_SETTINGS, SINGLE
        if operation == 'stale_rebind':
            settings = f.get_single(SINGLE)
            f.db.sql('SELECT name FROM `tabRecovery Company Settings` LIMIT 1')
            ready.set()
            if not committed.wait(30):
                raise RuntimeError('Registration did not finish')
            # A stale repeatable-read snapshot must not hide the registration
            # committed by the independent writer. Never commit this mutation.
            conflicts = 0
            for attempt in range(4):
                if attempt:
                    settings = f.get_single(SINGLE)
                settings.company = values['company']
                settings.receivable_account = values['receivable_account']
                try:
                    settings.save()
                except (f.QueryDeadlockError, f.QueryTimeoutError):
                    # This process owns the entire request transaction. The
                    # validators correctly propagate conflict 1020 unchanged.
                    f.db.rollback()
                    conflicts += 1
                    if attempt == 3:
                        raise
                    continue
                except f.ValidationError as exc:
                    results.put(dict(status='REBIND_REJECTED', error=str(exc), conflicts=conflicts))
                else:
                    results.put(dict(status='REBIND_WRONGLY_ALLOWED'))
                finally:
                    f.db.rollback()
                break
            return
        if ready is not None and not ready.wait(30):
            raise RuntimeError('Stale reader did not start')
        if barrier is not None:
            barrier.wait(timeout=30)
        conflicts = 0
        for attempt in range(4):
            try:
                doc = f.get_doc(dict(doctype=COMPANY_SETTINGS, **values)).insert()
                f.db.commit()
                results.put(dict(status='CREATED', name=doc.name, conflicts=conflicts))
                break
            except (f.QueryDeadlockError, f.QueryTimeoutError):
                f.db.rollback()
                conflicts += 1
                if attempt == 3:
                    raise
        if committed is not None:
            committed.set()
    except Exception as exc:
        f.db.rollback()
        results.put(dict(status='ERROR', error_type=type(exc).__name__, error=str(exc)))
    finally:
        f.destroy()


class ConfigurationConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.f = connect_qa()
        company = 'Recovery Configuration Race ' + uuid.uuid4().hex[:10]
        self.f.get_doc(dict(doctype='Company', company_name=company,
            abbr='R' + uuid.uuid4().hex[:7], country='Pakistan', default_currency='PKR')).insert()
        self.values = dict(company=company, receivable_account=self.f.db.get_value('Account',
            dict(company=company, account_type='Receivable', is_group=0), 'name'))
        self.f.db.commit()
        self.baseline = self.contents()
        self.f.db.rollback()

    def tearDown(self):
        self.f.db.rollback()
        self.assertEqual(self.contents(), self.baseline)
        self.f.db.rollback()
        self.f.destroy()

    def contents(self):
        data = {dt: self.f.db.sql(f'SELECT * FROM `tab{dt}` ORDER BY name', as_dict=True)
            for dt in ('Payment Entry', 'Journal Entry', 'Sales Invoice', 'Sales Order',
                       'GL Entry', 'Payment Ledger Entry')}
        data['settings'] = self.f.db.sql(
            "SELECT * FROM tabSingles WHERE doctype='Payment Recovery Settings' ORDER BY field",
            as_dict=True)
        return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()

    def run_writers(self, operations, *, stale=False):
        ctx = multiprocessing.get_context('spawn')
        results = ctx.Queue()
        barrier = None if stale else ctx.Barrier(len(operations))
        ready, committed = (ctx.Event(), ctx.Event()) if stale else (None, None)
        processes = [ctx.Process(target=writer,
            args=(operation, self.values, results, barrier, ready, committed))
            for operation in operations]
        for process in processes:
            process.start()
        try:
            return [results.get(timeout=45) for _ in processes]
        except Empty:
            self.fail('Private configuration writer timeout')
        finally:
            for process in processes:
                process.join(timeout=5)
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=5)
            results.close()

    def test_parallel_registrations_have_exactly_one_native_identity(self):
        output = self.run_writers(['insert', 'insert'])
        self.assertEqual(sorted(row['status'] for row in output), ['CREATED', 'ERROR'], output)
        error = next(row for row in output if row['status'] == 'ERROR')
        self.assertIn(error['error_type'], ('DuplicateEntryError', 'UniqueValidationError'))
        self.f.db.rollback()
        self.assertEqual(self.f.db.count('Recovery Company Settings',
            {'company': self.values['company']}), 1)

    def test_stale_default_editor_sees_independently_committed_registration(self):
        output = self.run_writers(['stale_rebind', 'insert'], stale=True)
        self.assertEqual(sorted(row['status'] for row in output), ['CREATED', 'REBIND_REJECTED'], output)
        error = next(row for row in output if row['status'] == 'REBIND_REJECTED')
        self.assertIn('existing configuration source', error['error'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
