"""Real dedicated forked RQ tests for company-bound jobs; no general queues."""
from uuid import uuid4
from unittest.mock import patch

import frappe
from frappe.utils.background_jobs import execute_job, get_redis_conn
from rq import Queue, Worker

from payment_recovery.tests.integration_forecasting import guard, SITE
from payment_recovery.tests.integration_company_jobs import CompanyJobIntegration


def company_forecast_with_conflict(company, clock, probe):
    guard()
    from payment_recovery.configuration.jobs import scheduled_forecast_cycle
    from payment_recovery.configuration.context import current_company
    from payment_recovery.forecasting import scheduler
    connection = get_redis_conn()
    original = scheduler.create_snapshot
    def create(settings, **kwargs):
        assert settings.company == company and current_company() == company
        count = connection.incr(probe)
        connection.expire(probe, 600)
        if count == 1:
            raise frappe.QueryDeadlockError('Synthetic company transaction conflict')
        return original(settings, **kwargs)
    with patch.object(scheduler, 'create_snapshot', side_effect=create), patch(
            'payment_recovery.forecasting.snapshots.today', return_value=clock), patch(
            'payment_recovery.forecasting.engine.today', return_value=clock):
        result = scheduled_forecast_cycle(company=company)
    assert current_company() is None
    return result


def main():
    guard()
    case = CompanyJobIntegration()
    case.setUpClass()
    connection = get_redis_conn()
    queue = Queue('pr-company-qa-' + uuid4().hex, connection=connection)
    probe = 'pr-company-retry-qa-' + uuid4().hex
    clock = case.clock()
    jobs = []
    try:
        for _ in range(2):
            jobs.append(queue.enqueue(execute_job, kwargs=dict(site=SITE,
                method='payment_recovery.tests.queue_company_jobs.company_forecast_with_conflict',
                event='cron', job_name='Synthetic company-bound forecasting QA',
                kwargs=dict(company=case.other, clock=clock, probe=probe), user='Administrator'),
                result_ttl=600))
        frappe.destroy()
        Worker([queue], connection=connection).work(burst=True, with_scheduler=False)
        for job in jobs:
            job.refresh()
            assert job.is_finished, 'Dedicated company job did not finish'
        values = [job.return_value() for job in jobs]
        assert [row['status'] for row in values] == ['CREATED', 'ALREADY_EXISTS'], values
        assert values[0]['snapshot'] == values[1]['snapshot']
        assert int(connection.get(probe)) == 3, 'Conflict must retry only its company unit'
        frappe.init(SITE)
        frappe.connect()
        doc = frappe.get_doc('Recovery Forecast Snapshot', values[0]['snapshot'])
        assert doc.company == case.other and doc.currency == 'USD'
        assert frappe.db.count('Recovery Forecast Snapshot', dict(
            company=case.fixture['company'], forecast_date=clock)) == 0
        assert case.contents() == case.baseline
        print('PASS: dedicated forked RQ, explicit durable company, bounded conflict retry, persisted USD snapshot, dedup, no default observation or financial/settings writes')
    finally:
        if not getattr(frappe.local, 'site', None):
            frappe.init(SITE)
            frappe.connect()
        case.tearDownClass()


if __name__ == '__main__':
    main()
