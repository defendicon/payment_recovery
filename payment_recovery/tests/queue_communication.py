"""Guarded real RQ fork/execute_job Phase6 tests; no general queue consumption."""
from uuid import uuid4
import frappe
from rq import Queue,Worker
from frappe.utils.background_jobs import execute_job,get_redis_conn
from payment_recovery.tests.integration_forecasting import guard,SITE


def scheduled_with_reminder_clock():
    """Advance only the internal reminder clock, guarded fictional site only."""
    guard()
    from unittest.mock import patch
    from frappe.utils import now_datetime,add_to_date
    from payment_recovery.communication.automation import scheduled_communication_cycle
    with patch('payment_recovery.communication.automation.now_datetime',
               return_value=add_to_date(now_datetime(),hours=2)):
        return scheduled_communication_cycle()


def run_jobs(queue,connection,methods):
    jobs=[queue.enqueue(execute_job,kwargs=dict(site=SITE,method=method,event='cron',
        job_name='Synthetic communication QA',kwargs={},user='Administrator'),result_ttl=600)
        for method in methods]
    frappe.destroy();Worker([queue],connection=connection).work(burst=True,with_scheduler=False)
    for job in jobs:
        job.refresh();assert job.is_finished,'Communication RQ job failed'
        assert job.return_value()['status']=='SUCCESS',job.return_value()
    frappe.init(SITE);frappe.connect()
    return jobs


def main():
    guard()
    from payment_recovery.tests.integration_communication_outbox import OutboxIntegration
    from payment_recovery.communication import service as s
    case=OutboxIntegration();case.setUpClass();case.setUp()
    escalation_rule=None
    connection=get_redis_conn();queue=Queue('pr-communication-qa-'+uuid4().hex,connection=connection)
    try:
        name=case.queued()
        # Isolate the job being verified from retained source rules; automation
        # selection is tested separately. Pending outbox dispatch remains enabled.
        case.config.enable_event_automation=0;case.config.enable_escalation=0
        case.config.save();frappe.db.commit()
        jobs=run_jobs(queue,connection,[
            'payment_recovery.communication.automation.scheduled_communication_cycle']*2)
        message=frappe.get_doc(s.MESSAGE,name)
        assert message.status=='Sent' and message.attempts==1
        assert message.provider_reference.startswith('mock-') and not message.delivered_on
        assert frappe.db.count(s.EVENT,{'message':name})==4
        assert jobs[0].return_value()['processed']>=1
        # Other retained synthetic work may be inspected on either cycle. The
        # exact message attempt and audit counts above prove no repeated send.
        print('PASS: real dedicated RQ fork, framework execute_job, scheduled outbox commit, duplicate cycle without resend; mock acceptance only')
        from payment_recovery.communication import escalation as e
        rule=case.rule('Internal ToDo')
        escalation_rule=frappe.get_doc(dict(doctype=e.RULE,company=case.company,
            title='Synthetic RQ source '+uuid4().hex,disabled=0,event_type='Inactivity',
            min_age_days=0,min_outstanding=100,min_missed_promises=0,inaction_days=0,
            due_within_days=3,priority='Any',risk_severity='Any',escalation_owner=case.fixture['manager'],
            sla_hours=1,reminder_hours=1)).insert()
        case.config.reload();case.config.update(dict(enable_event_automation=1,
            enable_external_delivery=0,enable_internal_tasks=1,enable_escalation=1));case.config.save()
        previous=frappe.get_all('Customer Recovery Account',filters={'company':case.company,
            'name':['<',case.account]},pluck='name',order_by='name desc',limit_page_length=1)
        frappe.cache.set_value('pr-communication-cursor:'+SITE+':'+case.company,previous[0] if previous else '')
        frappe.db.commit()
        run_jobs(queue,connection,['payment_recovery.communication.automation.scheduled_communication_cycle'])
        source=frappe.db.get_value(s.MESSAGE,{'rule':rule.name,'recovery_account':case.account},'name')
        assert source,'RQ did not select the source event'
        message=frappe.get_doc(s.MESSAGE,source)
        assert message.status=='Sent' and message.channel=='Internal ToDo' and message.task
        assert message.attempts==1
        opened=frappe.db.get_value(e.ESCALATION,{'rule':escalation_rule.name,'recovery_account':case.account},'name')
        assert opened,'RQ did not open the eligible internal escalation'
        run_jobs(queue,connection,['payment_recovery.tests.queue_communication.scheduled_with_reminder_clock']*2)
        document=frappe.get_doc(e.ESCALATION,opened)
        assert document.reminder_task and document.status=='Open'
        assert frappe.db.get_value('ToDo',document.reminder_task,'allocated_to')==case.fixture['manager']
        assert frappe.db.count(e.EVENT,{'escalation':opened})==2,'Duplicate reminder audit/task'
        assert frappe.db.get_value(s.MESSAGE,source,'attempts')==1
        assert not case.config.enable_external_delivery
        print('PASS: real RQ source selection, internal-only event ToDo, independent escalation opening, reminder clock and repeated-cycle dedup; external delivery OFF')
    finally:
        if not getattr(frappe.local,'site',None):frappe.init(SITE);frappe.connect()
        if escalation_rule and frappe.db.exists('Recovery Escalation Rule',escalation_rule.name):
            escalation_rule.reload();escalation_rule.disabled=1;escalation_rule.save();frappe.db.commit()
        case.tearDown();case.tearDownClass();frappe.destroy()


if __name__=='__main__':main()
