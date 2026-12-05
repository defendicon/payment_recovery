"""Real forked RQ/native sales boundaries; consume only a dedicated QA queue."""
from uuid import uuid4

import frappe
from frappe.utils.background_jobs import execute_job, get_redis_conn
from rq import Queue, Worker

from payment_recovery.tests.http_enforcement import SalesEnforcementHTTP
from payment_recovery.tests.integration_forecasting import guard, SITE


def native_sales_submission(name):
    guard()
    doc = frappe.get_doc('Sales Order', name)
    doc.check_permission('submit')
    if doc.docstatus == 1:
        return dict(status='ALREADY_SUBMITTED', document=name)
    doc.submit()
    return dict(status='SUBMITTED', document=name)


def run(queue, connection, name, user):
    job = queue.enqueue(execute_job, kwargs=dict(site=SITE,
        method='payment_recovery.tests.queue_enforcement.native_sales_submission',
        event=None, job_name='Synthetic native sales enforcement QA',
        kwargs=dict(name=name), user=user), result_ttl=600, failure_ttl=600)
    frappe.destroy()
    Worker([queue], connection=connection).work(burst=True, with_scheduler=False)
    job.refresh()
    frappe.init(SITE)
    frappe.connect()
    frappe.set_user('Administrator')
    return job


def main():
    case = SalesEnforcementHTTP()
    case.setUpClass()
    connection = get_redis_conn()
    queue = Queue('pr-sales-qa-' + uuid4().hex, connection=connection)
    order = case.orders[0]
    try:
        blocked = run(queue, connection, order, case.users['writer'])
        assert blocked.is_failed, 'Native Block was bypassed by background creation'
        assert 'NO_APPROVED_LIMIT' in blocked.exc_info
        assert frappe.db.get_value('Sales Order', order, 'docstatus') == 0
        events = frappe.get_all('Recovery Sales Decision', filters=dict(company=case.company,
            customer=case.customer,sales_document=order), pluck='outcome')
        assert events == ['BLOCK'], events
        assert case.contents() == case.baseline
        config = frappe.get_doc('Recovery Sales Policy', case.config.name)
        config.sales_order_mode = 'Warning'
        config.save()
        frappe.db.commit()
        allowed = run(queue, connection, order, case.users['writer'])
        assert allowed.is_finished and allowed.return_value()['status'] == 'SUBMITTED'
        assert frappe.db.get_value('Sales Order', order, 'docstatus') == 1
        repeated = run(queue, connection, order, case.users['writer'])
        assert repeated.is_finished and repeated.return_value()['status'] == 'ALREADY_SUBMITTED'
        events = frappe.get_all('Recovery Sales Decision', filters=dict(company=case.company,
            customer=case.customer,sales_document=order), pluck='outcome')
        assert sorted(events) == ['BLOCK','WARN'], events
        assert case.contents() == case.baseline
        print('PASS dedicated actual forked RQ/native named-user submit, Block rollback/durable rejection, Warning persistence, repeated document idempotency and full existing accounting/settings hashes; no general queue or messages')
    finally:
        if not getattr(frappe.local,'site',None):
            frappe.init(SITE)
            frappe.connect()
        case.tearDownClass()


if __name__ == '__main__':
    main()
