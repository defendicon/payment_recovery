"""Real dedicated forked RQ health success/failure/recovery; private QA only.

Retains a unique native invoice/customer and service-owned health/risk evidence.
Restores temporary QA flags/actor and disables the dedicated actor afterward.
No general queue, transport, source accounting update or deletion is invoked.
"""
from uuid import uuid4
from unittest.mock import patch

import frappe
from rq import Queue, Worker
from frappe.utils.background_jobs import execute_job, get_redis_conn

from payment_recovery.tests.integration_forecasting import guard, SITE, setup_fixture
from payment_recovery.tests.integration_aging import AgingIntegration
from payment_recovery.tests.concurrency_commitments import CommitmentConcurrency


def credit_health_job(company, customer, fail=False):
    guard()
    from payment_recovery.configuration.jobs import scheduled_credit_cycle
    from payment_recovery.credit import scheduler, aging_health
    from frappe.utils import now_datetime
    if not fail:
        return scheduled_credit_cycle(company=company)
    def failing_stage(dry_run):
        assert dry_run is False
        # A normal service write must roll back when this stage fails.
        aging_health.record(company, customer, 'REVIEW', now_datetime())
        raise RuntimeError('Synthetic RQ stage failure; never log this body')
    with patch.object(scheduler, 'sync_scheduled_aging', side_effect=failing_stage):
        return scheduled_credit_cycle(company=company)


def main():
    guard()
    fixture = setup_fixture()
    fields = ('default_recovery_user', 'enable_credit_automation', 'enable_credit_risk_register',
              'enable_aging_risk', 'aging_overdue_threshold', 'aging_30_threshold',
              'aging_60_threshold', 'aging_90_threshold', 'aging_credit_threshold',
              'enable_credit_notifications', 'enable_credit_todo')
    settings = frappe.get_single('Payment Recovery Settings')
    previous = {field: settings.get(field) for field in fields}
    case = AgingIntegration('runTest')
    case.fixture = fixture
    case.f = frappe
    user = None
    try:
        # Reuse native invoice setup, deliberately committing unique synthetic
        # fixtures for the independent worker. Do not call rollback-only tearDown.
        case.setUp()
        user = case.user
        frappe.set_user('Administrator')
        settings = frappe.get_single('Payment Recovery Settings')
        settings.enable_credit_notifications = settings.enable_credit_todo = 0
        settings.save()
        frappe.db.commit()
        baseline = CommitmentConcurrency.contents(case)
        connection = get_redis_conn()
        queue = Queue('pr-aging-health-qa-'+uuid4().hex, connection=connection)
        for fail, expected in ((False, 'SUCCESS'), (True, 'PARTIAL_FAILURE'), (False, 'SUCCESS')):
            job = queue.enqueue(execute_job, kwargs=dict(site=SITE,
                method='payment_recovery.tests.queue_aging_health.credit_health_job',
                event='cron', job_name='Synthetic durable aging health QA',
                kwargs=dict(company=fixture['company'], customer=case.customer, fail=fail),
                user='Administrator'), result_ttl=600)
            frappe.destroy()
            Worker([queue], connection=connection).work(burst=True, with_scheduler=False)
            job.refresh()
            assert job.is_finished, 'Dedicated health RQ job did not finish'
            result = job.return_value()
            assert result['status'] == expected, result
            frappe.init(SITE)
            frappe.connect()
            frappe.set_user('Administrator')
            assert CommitmentConcurrency.contents(case) == baseline, 'RQ changed source accounting/settings'
            from payment_recovery.credit import aging_health, aging_reporting
            customer_health = frappe.get_doc(aging_health.DT, aging_health.identity(fixture['company'], case.customer))
            # The injected pending REVIEW write must be rolled back on failure.
            assert customer_health.assessment_status == 'VERIFIED'
            company_health = frappe.get_doc(aging_health.DT, aging_health.identity(fixture['company']))
            assert company_health.assessment_status == ('FAILED' if fail else 'COMPLETED')
            risk = frappe.get_doc('Credit Risk Register', dict(company=fixture['company'],
                customer=case.customer, risk_code='OVERDUE_RECEIVABLES'))
            assert risk.risk_status == 'Open' and float(risk.risk_amount) == 200
            summary = aging_reporting.summarize_aging_records([risk.as_dict()])
            assert summary['collectible_overdue'] == (0 if fail else 200)
            assert frappe.db.count(aging_health.DT, dict(company=fixture['company'], customer=case.customer)) == 1
        print('PASS dedicated real RQ health persistence, pending-stage rollback, sanitized failure commit, nested PARTIAL_FAILURE, current suppression and verified recovery; all12 source tables/raw Singles unchanged; external features OFF')
    finally:
        if not getattr(frappe.local, 'site', None):
            frappe.init(SITE)
            frappe.connect()
        frappe.db.rollback()
        frappe.set_user('Administrator')
        settings = frappe.get_single('Payment Recovery Settings')
        settings.update(previous)
        settings.save()
        if user and frappe.db.exists('User', user):
            frappe.get_doc('User', user).update(dict(enabled=0)).save()
        frappe.db.commit()
        assert all(frappe.get_single('Payment Recovery Settings').get(field) == value
                   for field, value in previous.items())
        frappe.destroy()


if __name__ == '__main__':
    main()
