"""Real RQ / Frappe execute_job verification, private synthetic site only.

Run from the guarded QA sites directory with the bench Python. A dedicated
queue consumes only these jobs; it never drains general notification queues.
"""
import uuid
from unittest.mock import patch
import frappe
from rq import Queue, Worker
from frappe.utils.background_jobs import execute_job, get_redis_conn
from payment_recovery.tests.integration_forecasting import guard, setup_fixture, SITE


def scheduled_with_conflict_probe(probe):
    """Inject one wrapped DB conflict at the service boundary, on QA only."""
    guard()
    from payment_recovery.forecasting import scheduler
    connection = get_redis_conn()
    original = scheduler.create_snapshot
    def create(*args, **kwargs):
        attempt = connection.incr(probe)
        connection.expire(probe, 600)
        if attempt == 1:
            raise frappe.QueryDeadlockError('synthetic 1020')
        return original(*args, **kwargs)
    with patch.object(scheduler, 'create_snapshot', side_effect=create):
        return scheduler.scheduled_forecast_cycle()


def main():
    guard()
    setup_fixture()
    connection = get_redis_conn()
    queue = Queue('payment-recovery-qa-' + uuid.uuid4().hex, connection=connection)
    settings = frappe.get_single('Payment Recovery Settings')
    settings.forecast_horizon = 19
    settings.save()
    from payment_recovery.forecasting import snapshots
    with patch.object(snapshots,'today',return_value='1999-11-01'), patch('payment_recovery.forecasting.engine.today',return_value='1999-11-01'):
        expired = snapshots.create_snapshot(settings,days=3)['snapshot']
    frappe.db.commit()
    probe = 'payment-recovery-qa-retry-' + uuid.uuid4().hex
    jobs = []
    for method, kwargs in [
        ('payment_recovery.tests.queue_forecasting.scheduled_with_conflict_probe', {'probe': probe}),
        ('payment_recovery.forecasting.scheduler.scheduled_forecast_cycle', {}),
        ('payment_recovery.forecasting.retention.scheduled_retention_cycle', {}),
    ]:
        jobs.append(queue.enqueue(execute_job, kwargs=dict(site=SITE,
            method=method, event='daily', job_name='Synthetic forecasting QA',
            kwargs=kwargs, user='Administrator'), result_ttl=600))
    # A worker parent must not leave a SQL connection for its fork to inherit.
    frappe.destroy()
    # Plain RQ worker exercises fork + framework job transactions, without
    # FrappeWorker's unrelated automatic scheduler thread.
    Worker([queue], connection=connection).work(burst=True, with_scheduler=False)
    values = []
    for job in jobs:
        job.refresh()
        assert job.is_finished, f'RQ job failed: {job.id}'
        values.append(job.return_value())
    assert all(v['status'] in ('CREATED', 'ALREADY_EXISTS') for v in values[:2]), values
    assert values[1]['status'] == 'ALREADY_EXISTS', values
    assert values[0]['snapshot'] == values[1]['snapshot'], values
    assert values[2]['status'] == 'SUCCESS' and expired in values[2]['deleted_snapshots'], values
    assert int(connection.get(probe)) == 2, 'Whole-job conflict retry did not execute'
    frappe.init(SITE)
    frappe.connect()
    assert frappe.db.exists('Recovery Forecast Snapshot', values[0]['snapshot'])
    assert not frappe.db.exists('Recovery Forecast Snapshot',expired)
    assert frappe.db.count('Recovery Forecast Retention Event',{'snapshot_id':expired}) == 1
    print('PASS: real RQ forked jobs, whole-job conflict retry, enabled persistence, unified duplicate result and durable retention audit')
    frappe.destroy()


if __name__ == '__main__':
    main()
