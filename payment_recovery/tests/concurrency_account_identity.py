"""Independent arbitrary-key writers; private socket-only synthetic site."""
import hashlib
import json
import multiprocessing
from queue import Empty
import unittest
from uuid import uuid4

from payment_recovery.tests.concurrency_forecasting import connect_qa


def writer(values, barrier, results, raw):
    f = connect_qa()
    try:
        # Both sessions establish a snapshot before either writer proceeds.
        f.db.sql('SELECT name FROM `tabCustomer Recovery Account` LIMIT 1')
        barrier.wait(timeout=30)
        for attempt in range(4):
            try:
                doc = f.get_doc(dict(doctype='Customer Recovery Account', **values))
                if raw:
                    doc.name = uuid4().hex
                    doc.db_insert()
                else:
                    doc.insert()
                f.db.commit()
                results.put({'status': 'CREATED', 'conflicts': attempt})
                return
            except (f.QueryDeadlockError, f.QueryTimeoutError):
                f.db.rollback()
                if attempt == 3:
                    raise
    except Exception as exc:
        f.db.rollback()
        results.put({'status': 'ERROR', 'error_type': type(exc).__name__})
    finally:
        f.destroy()


class AccountIdentityConcurrency(unittest.TestCase):
    def setUp(self):
        self.f = connect_qa()
        self.company = self.f.db.get_single_value('Payment Recovery Settings', 'company')
        self.assertTrue(self.company)
        self.customer = self.f.get_doc(dict(doctype='Customer',
            customer_name='Synthetic Identity Race ' + uuid4().hex[:12],
            customer_type='Company', customer_group='Recovery QA Customers',
            territory='All Territories')).insert().name
        self.f.db.commit()
        self.old_names = self.f.get_all('Customer Recovery Account', pluck='name')
        self.baseline = self.contents()
        self.f.db.rollback()

    def contents(self):
        f = self.f
        rows = {dt: f.db.sql('SELECT * FROM `tab' + dt + '` ORDER BY name', as_dict=True)
            for dt in ('Payment Entry', 'Journal Entry', 'Sales Invoice', 'Sales Order',
                       'GL Entry', 'Payment Ledger Entry', 'Recovery Assignment Log')}
        rows['owner'] = f.db.sql("SELECT * FROM tabSingles WHERE doctype='Payment Recovery Settings' ORDER BY field", as_dict=True)
        rows['old_accounts'] = f.get_all('Customer Recovery Account',
            filters={'name': ['in', self.old_names]}, fields=['*'], order_by='name')
        return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()

    def tearDown(self):
        try:
            self.f.db.rollback()
            self.assertEqual(self.contents(), self.baseline)
        finally:
            self.f.db.rollback()
            self.f.destroy()

    def run_race(self, raw):
        ctx = multiprocessing.get_context('spawn')
        barrier, results = ctx.Barrier(2), ctx.Queue()
        processes = [ctx.Process(target=writer, args=(dict(company=self.company,
            customer=self.customer, recovery_key='independent-' + uuid4().hex),
            barrier, results, raw)) for _ in range(2)]
        for process in processes:
            process.start()
        try:
            output = [results.get(timeout=60) for _ in processes]
            self.assertEqual(sorted(row['status'] for row in output), ['CREATED', 'ERROR'], output)
            error = next(row for row in output if row['status'] == 'ERROR')
            self.assertEqual(error['error_type'], 'UniqueValidationError', output)
        except Empty:
            self.fail('Independent identity writer timed out')
        finally:
            for process in processes:
                process.join(timeout=5)
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=5)
            results.close()
        self.f.db.rollback()
        self.assertEqual(self.f.db.count('Customer Recovery Account',
            {'company': self.company, 'customer': self.customer}), 1)

    def test_native_different_key_writers_have_exactly_one_pair(self):
        self.run_race(raw=False)

    def test_raw_different_key_writers_have_exactly_one_pair(self):
        self.run_race(raw=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
