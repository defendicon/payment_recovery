"""Independent DB sessions / guarded site / no real transport concurrency QA."""
import multiprocessing
from queue import Empty
from uuid import uuid4
from time import sleep
from unittest.mock import patch

from payment_recovery.tests.integration_forecasting import guard
from payment_recovery.tests.concurrency_forecasting import connect_qa


def writer(operation,values,barrier,results,ready=None):
    frappe=connect_qa()
    from payment_recovery.communication import service as s,outbox,automation,adapters,webhook
    try:
        if operation=='dispatch_gated':
            # Establish a genuinely older snapshot before the policy writer.
            assert s.get_policy(values['company']).enable_external_delivery
        barrier.wait(timeout=30)
        for attempt in range(4):
            try:
                if operation=='pause_policy':
                    config=frappe.get_doc(s.POLICY,values['policy'],for_update=True)
                    config.enable_external_delivery=0;config.save();ready.set();sleep(0.4)
                    result={'status':'POLICY_DISABLED'}
                elif operation=='dispatch_gated':
                    if not ready.wait(timeout=30):raise AssertionError('Policy race did not acquire its row')
                    original=adapters.MockProvider.send
                    def gated_send(provider,**payload):
                        frappe.cache.incrby(values['probe'],1)
                        return original(provider,**payload)
                    with patch.object(adapters.MockProvider,'send',gated_send):
                        result=outbox.dispatch_one(values['message'])
                elif operation=='draft':result=s.create_manual_draft(**values)
                elif operation=='event':result=automation.queue_event(**values)
                elif operation=='dispatch':
                    original=adapters.MockProvider.send
                    def send(provider,**payload):
                        frappe.cache.incrby(values['probe'],1)
                        sleep(0.25)
                        return original(provider,**payload)
                    with patch.object(adapters.MockProvider,'send',send):
                        result=outbox.dispatch_one(values['message'])
                elif operation=='callback':result=webhook.apply_status(**values)
                else:raise ValueError('Unknown synthetic operation')
                frappe.db.commit();results.put(result);break
            except (frappe.QueryDeadlockError,frappe.QueryTimeoutError):
                frappe.db.rollback()
                if attempt==3:raise
    except Exception as exc:
        frappe.db.rollback();results.put(dict(status='ERROR',error_type=type(exc).__name__,error=str(exc)))
    finally:frappe.destroy()


def race(operation,values):
    context=multiprocessing.get_context('spawn');barrier=context.Barrier(2);results=context.Queue()
    workers=[context.Process(target=writer,args=(operation,values,barrier,results)) for _ in range(2)]
    for process in workers:process.start()
    try:
        output=[results.get(timeout=60) for _ in workers]
        assert not any(row['status']=='ERROR' for row in output),output
        return output
    except Empty:raise AssertionError('Communication race timed out')
    finally:
        for process in workers:
            process.join(timeout=5)
            if process.is_alive():process.terminate();process.join(timeout=5)
        results.close()


def policy_race(values):
    context=multiprocessing.get_context('spawn');barrier=context.Barrier(2)
    ready=context.Event();results=context.Queue()
    workers=[context.Process(target=writer,args=(operation,values,barrier,results,ready))
             for operation in ('pause_policy','dispatch_gated')]
    for process in workers:process.start()
    try:
        output=[results.get(timeout=60) for _ in workers]
        assert sorted(row['status'] for row in output)==['DISABLED','POLICY_DISABLED'],output
    except Empty:raise AssertionError('Policy disable race timed out')
    finally:
        for process in workers:
            process.join(timeout=5)
            if process.is_alive():process.terminate();process.join(timeout=5)
        results.close()


def main():
    guard()
    import frappe
    from payment_recovery.tests.integration_communication_outbox import OutboxIntegration
    from payment_recovery.communication import service as s,outbox
    case=OutboxIntegration();case.setUpClass();case.setUp()
    try:
        template=case.template();account=case.account;request=uuid4().hex
        args=dict(recovery_account=account,template=template,request_id=request)
        frappe.db.commit();frappe.destroy()
        result=race('draft',args)
        assert sorted(row['status'] for row in result)==['ALREADY_EXISTS','DRAFT'],result
        assert len({row['message'] for row in result})==1,result
        frappe=connect_qa();name=result[0]['message'];s.queue_manual(name);frappe.db.commit()
        probe='pr-qa-communication-send-'+uuid4().hex
        frappe.cache.set(probe,0,ex=600);frappe.destroy()
        result=race('dispatch',dict(message=name,probe=probe))
        assert all(row['status'] in ('SENDING','SENT') for row in result),result
        frappe=connect_qa()
        assert int(frappe.cache.get(probe))==1,'Duplicate provider invocation'
        assert frappe.get_doc(s.MESSAGE,name).status=='Sent'
        message=frappe.get_doc(s.MESSAGE,name);args=case.callback(message,'Delivered');frappe.destroy()
        result=race('callback',args)
        assert sorted(row['status'] for row in result)==['DUPLICATE','RECORDED'],result
        frappe=connect_qa();rule=case.rule();frappe.db.commit();frappe.destroy()
        result=race('event',dict(account_name=account,rule_name=rule.name))
        assert sorted(row['queued'] for row in result)==[0,1],result
        frappe=connect_qa()
        assert frappe.db.count(s.MESSAGE,{'rule':rule.name})==1
        gated=case.queued();config=case.config.name;company=case.company
        probe='pr-qa-policy-dispatch-'+uuid4().hex;frappe.cache.set(probe,0,ex=600)
        frappe.db.commit();frappe.destroy()
        policy_race(dict(message=gated,policy=config,company=company,probe=probe))
        frappe=connect_qa()
        assert int(frappe.cache.get(probe))==0,'Provider ran after an earlier policy disable'
        assert frappe.get_doc(s.MESSAGE,gated).status=='Queued'
        print('PASS: five real independent-session races: draft identity, one provider invocation, callback replay, event dedup and current policy disable versus stale dispatch snapshot')
    finally:
        if not getattr(frappe.local,'site',None):frappe=connect_qa()
        case.tearDown();case.tearDownClass();frappe.destroy()


if __name__=='__main__':main()
