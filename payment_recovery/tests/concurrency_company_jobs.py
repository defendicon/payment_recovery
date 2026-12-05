"""Independent company snapshot/manual/scheduler transactions, synthetic only."""
import multiprocessing
from queue import Empty
import unittest
from unittest.mock import patch

from payment_recovery.tests.concurrency_forecasting import connect_qa
from payment_recovery.tests import integration_company_jobs as integration


def writer(company, clock, operation, barrier, results):
    f = connect_qa()
    try:
        from payment_recovery.configuration.context import company_context, current_company
        from payment_recovery.configuration.jobs import scheduled_forecast_cycle
        from payment_recovery.forecasting.snapshots import create_snapshot
        from payment_recovery.recovery import get_settings
        with patch('payment_recovery.forecasting.snapshots.today', return_value=clock), patch(
                'payment_recovery.forecasting.engine.today', return_value=clock):
            barrier.wait(timeout=30)
            for attempt in range(4):
                try:
                    if operation == 'scheduled':
                        result = scheduled_forecast_cycle(company=company)
                    else:
                        with company_context(company):
                            result = create_snapshot(get_settings(), days=41)
                        f.db.commit()
                    assert current_company() is None
                    results.put(result)
                    break
                except (f.QueryDeadlockError, f.QueryTimeoutError):
                    f.db.rollback()
                    if attempt == 3:
                        raise
    except Exception as exc:
        f.db.rollback()
        results.put(dict(status='ERROR', error_type=type(exc).__name__))
    finally:
        f.destroy()


class CompanyJobConcurrency(unittest.TestCase):
    setUpClass = classmethod(integration.CompanyJobIntegration.setUpClass.__func__)
    tearDownClass = classmethod(integration.CompanyJobIntegration.tearDownClass.__func__)
    contents = integration.CompanyJobIntegration.contents
    clock = integration.CompanyJobIntegration.clock
    setUp = integration.CompanyJobIntegration.setUp
    tearDown = integration.CompanyJobIntegration.tearDown

    def race(self, operations):
        ctx = multiprocessing.get_context('spawn')
        barrier = ctx.Barrier(len(operations))
        results = ctx.Queue()
        clock = self.clock()
        processes = [ctx.Process(target=writer, args=(company, clock, operation, barrier, results))
                     for company, operation in operations]
        for process in processes:
            process.start()
        try:
            output = [results.get(timeout=60) for _ in processes]
        except Empty:
            self.fail('Private company concurrency timeout')
        finally:
            for process in processes:
                process.join(timeout=5)
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=5)
            results.close()
        return output, clock

    def test_same_company_manual_writers_have_one_immutable_identity(self):
        output, clock = self.race([(self.other, 'manual')] * 2)
        self.assertEqual(sorted(row['status'] for row in output), ['ALREADY_EXISTS', 'CREATED'], output)
        self.assertEqual(output[0]['snapshot'], output[1]['snapshot'])

    def test_same_company_manual_scheduler_share_deduplication(self):
        output, clock = self.race([(self.other, 'manual'), (self.other, 'scheduled')])
        self.assertEqual(sorted(row['status'] for row in output), ['ALREADY_EXISTS', 'CREATED'], output)
        self.assertEqual(output[0]['snapshot'], output[1]['snapshot'])

    def test_same_customer_different_company_transactions_do_not_deduplicate(self):
        import frappe
        output, clock = self.race([(self.other, 'manual'), (self.fixture['company'], 'manual')])
        self.assertEqual([row['status'] for row in output], ['CREATED', 'CREATED'], output)
        self.assertNotEqual(output[0]['snapshot'], output[1]['snapshot'])
        frappe.db.rollback()
        identities = {(doc.company, doc.currency) for doc in (
            frappe.get_doc('Recovery Forecast Snapshot', row['snapshot']) for row in output)}
        self.assertEqual(identities, {(self.other, 'USD'), (self.fixture['company'], 'PKR')})


if __name__ == '__main__':
    unittest.main(verbosity=2)
