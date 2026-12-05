"""True native sales submissions with old snapshots; private synthetic QA only.

Retains fictional draft/submitted orders and immutable audit, restores every
temporary policy mode. No existing accounting, owner settings or queues changed.
"""
import hashlib
import json
import multiprocessing
from queue import Empty
import unittest
from uuid import uuid4

from payment_recovery.tests.concurrency_forecasting import connect_qa


def submitter(name, barrier, results):
    f = connect_qa()
    try:
        f.db.sql('SELECT name FROM `tabSales Order` LIMIT 1')
        barrier.wait(timeout=30)
        for attempt in range(4):
            try:
                f.get_doc('Sales Order', name).submit()
                f.db.commit()
                results.put(dict(status='SUBMITTED', conflicts=attempt, name=name))
                return
            except (f.QueryDeadlockError, f.QueryTimeoutError):
                f.db.rollback()
                if attempt == 3:
                    raise
            except f.ValidationError as exc:
                if 'APPROVED_LIMIT_EXCEEDED' not in str(exc):
                    raise
                f.db.rollback()
                results.put(dict(status='BLOCKED', conflicts=attempt, name=name))
                return
    except Exception as exc:
        f.db.rollback()
        results.put(dict(status='ERROR', error_type=type(exc).__name__))
    finally:
        f.destroy()


def edit_draft(name, results):
    f=connect_qa()
    try:
        doc=f.get_doc('Sales Order',name)
        doc.items[0].rate=200
        doc.save()
        f.db.commit()
        results.put('UPDATED')
    except Exception as exc:
        f.db.rollback()
        results.put(type(exc).__name__)
    finally:
        f.destroy()


def submit_same_draft(name, barrier, results):
    f=connect_qa()
    try:
        f.get_doc('Sales Order',name)  # Both writers establish the old draft snapshot.
        barrier.wait(timeout=30)
        for attempt in range(4):
            try:
                doc=f.get_doc('Sales Order',name)
                if doc.docstatus==1:
                    results.put('ALREADY_SUBMITTED')
                    return
                doc.submit()
                f.db.commit()
                results.put('SUBMITTED')
                return
            except (f.QueryDeadlockError,f.QueryTimeoutError,f.TimestampMismatchError):
                f.db.rollback()
                if attempt==3:
                    raise
    except Exception as exc:
        f.db.rollback()
        results.put(type(exc).__name__)
    finally:
        f.destroy()


class SalesEnforcementConcurrency(unittest.TestCase):
    def setUp(self):
        from frappe.utils import today, now_datetime
        self.f = f = connect_qa()
        self.old = self.contents()
        company = self.company = 'Recovery Sales Enforcement QA'
        if not f.db.exists('Company', company):
            f.get_doc(dict(doctype='Company', company_name=company, abbr='RSEQA',
                country='Pakistan', default_currency='PKR')).insert()
        receivable = f.db.get_value('Account', dict(company=company, account_type='Receivable', is_group=0), 'name')
        if not f.db.exists('Recovery Company Settings', {'company':company}):
            f.get_doc(dict(doctype='Recovery Company Settings', company=company,
                receivable_account=receivable, minimum_balance=100, high_priority_balance=100000,
                default_interval=3, high_priority_interval=2)).insert()
        name = f.db.get_value('Recovery Sales Policy', {'company':company}, 'name')
        self.config = f.get_doc('Recovery Sales Policy', name) if name else f.get_doc(
            dict(doctype='Recovery Sales Policy', company=company))
        self.original_modes = {key:self.config.get(key) or 'OFF'
            for key in ('sales_order_mode','delivery_note_mode','sales_invoice_mode')}
        self.original_limit = self.config.check_approved_limit
        self.original_hold = self.config.check_credit_hold
        self.reviewer = None
        self.config.update(dict(sales_order_mode='Block', delivery_note_mode='OFF',
            sales_invoice_mode='OFF', check_approved_limit=1))
        self.config.save()
        self.customer = f.get_doc(dict(doctype='Customer', customer_name='Recovery Sales Race '+uuid4().hex[:10],
            customer_type='Company',customer_group='Recovery QA Customers',territory='All Territories')).insert().name
        item = 'QA-Sales-Race-'+uuid4().hex[:10]
        f.get_doc(dict(doctype='Item',item_code=item,item_name=item,item_group='All Item Groups',
            stock_uom='Nos',is_stock_item=0)).insert()
        f.get_doc(dict(doctype='Credit Limit Request',name=uuid4().hex,company=company,
            customer=self.customer,currency='PKR',requested_limit=100,request_status='Approved',
            decided_on=now_datetime(),decided_by='Administrator')).db_insert()
        self.orders=[]
        for _ in range(2):
            doc=f.get_doc(dict(doctype='Sales Order',company=company,customer=self.customer,
                transaction_date=today(),delivery_date=today(),currency='PKR',conversion_rate=1,
                selling_price_list='Standard Selling',plc_conversion_rate=1,
                items=[dict(item_code=item,qty=1,rate=100,delivery_date=today())])).insert()
            self.orders.append(doc.name)
        f.db.commit()
        # Exclude only these new synthetic documents, not all future table contents.
        self.baseline = self.contents(exclude=self.orders)
        self.assertEqual(self.old, self.baseline)
        f.db.rollback()

    def contents(self, exclude=()):
        rows={dt:self.f.db.sql('SELECT * FROM `tab'+dt+'` ORDER BY name',as_dict=True)
            for dt in ('Payment Entry','Journal Entry','Sales Invoice','Sales Order','GL Entry','Payment Ledger Entry')}
        rows['Sales Order']=[r for r in rows['Sales Order'] if r.name not in exclude]
        rows['owner']=self.f.db.sql("SELECT * FROM tabSingles WHERE doctype='Payment Recovery Settings' ORDER BY field",as_dict=True)
        return hashlib.sha256(json.dumps(rows,sort_keys=True,default=str).encode()).hexdigest()

    def tearDown(self):
        f=self.f
        try:
            f.db.rollback()
            f.set_user('Administrator')
            config=f.get_doc('Recovery Sales Policy',self.config.name)
            config.update({**self.original_modes,'check_approved_limit':self.original_limit or 0,
                'check_credit_hold':self.original_hold or 0})
            config.save()
            if self.reviewer:
                f.get_doc('User',self.reviewer).update(dict(enabled=0)).save()
            f.db.commit()
            self.assertEqual(self.contents(exclude=self.orders),self.baseline)
        finally:
            f.db.rollback()
            f.destroy()

    def test_native_old_snapshot_submissions_allow_exactly_one_and_persist_rejected_audit(self):
        f=self.f
        ctx=multiprocessing.get_context('spawn')
        barrier,results=ctx.Barrier(2),ctx.Queue()
        workers=[ctx.Process(target=submitter,args=(name,barrier,results)) for name in self.orders]
        for worker in workers:
            worker.start()
        try:
            output=[results.get(timeout=60) for _ in workers]
            self.assertEqual(sorted(r['status'] for r in output),['BLOCKED','SUBMITTED'],output)
        except Empty:
            self.fail('Independent native sales submission timed out')
        finally:
            for worker in workers:
                worker.join(timeout=5)
                if worker.is_alive():
                    worker.terminate()
                    worker.join(timeout=5)
            results.close()
        f.db.rollback()
        self.assertEqual(sorted(f.get_all('Sales Order',filters={'name':['in',self.orders]},pluck='docstatus')),[0,1])
        events=f.get_all('Recovery Sales Decision',filters={'customer':self.customer},fields=['outcome','exposure','sales_document'])
        self.assertEqual(sorted(r.outcome for r in events),['ALLOW','BLOCK'])
        self.assertEqual(sorted(r.exposure for r in events),[100,200])
        self.assertEqual({r.sales_document for r in events},set(self.orders))
        self.assertEqual(f.db.count('GL Entry',{'party':self.customer,'company':self.company}),0)

    def test_monitor_does_not_mix_authorized_snapshot_with_newly_committed_sources(self):
        from payment_recovery.enforcement.api import monitor_document
        f=self.f
        first=monitor_document('Sales Order',self.orders[1])
        self.assertEqual(first['facts']['total_credit_exposure'],0)
        ctx=multiprocessing.get_context('spawn')
        results=ctx.Queue()
        barrier=ctx.Barrier(1)
        worker=ctx.Process(target=submitter,args=(self.orders[0],barrier,results))
        worker.start()
        try:
            self.assertEqual(results.get(timeout=60)['status'],'SUBMITTED')
        finally:
            worker.join(timeout=5)
            if worker.is_alive():
                worker.terminate()
                worker.join(timeout=5)
            results.close()
        # The permission-complete snapshot remains authoritative for this read.
        self.assertEqual(monitor_document('Sales Order',self.orders[1])['facts']['total_credit_exposure'],0)
        f.db.rollback()
        # A new request/transaction authorizes and sees the committed source.
        self.assertEqual(monitor_document('Sales Order',self.orders[1])['facts']['total_credit_exposure'],100)

    def test_exception_request_fingerprints_current_draft_after_independent_edit(self):
        from frappe.utils import today
        from payment_recovery.enforcement import access,exceptions
        f=self.f
        old=f.get_doc('Sales Order',self.orders[0])
        self.assertEqual(old.base_grand_total,100)
        ctx=multiprocessing.get_context('spawn')
        results=ctx.Queue()
        worker=ctx.Process(target=edit_draft,args=(self.orders[0],results))
        worker.start()
        try:
            self.assertEqual(results.get(timeout=60),'UPDATED')
        finally:
            worker.join(timeout=5)
            if worker.is_alive():
                worker.terminate()
                worker.join(timeout=5)
            results.close()
        # Source permission reads can still see100, so request must reread parent
        # AND children with current locks before binding the exception digest.
        self.assertEqual(f.get_doc('Sales Order',self.orders[0]).base_grand_total,100)
        try:
            requested=exceptions.request_exception('Sales Order',self.orders[0],200,today(),
                'Synthetic current draft after independent edit')
        except (f.QueryDeadlockError,f.QueryTimeoutError):
            # MariaDB CHECKREAD1020 can reject promotion of the old snapshot.
            # This test owns the transaction, just like a whole HTTP retry; the
            # service cannot commit/refresh a caller's unrelated pending work.
            f.db.rollback()
            requested=exceptions.request_exception('Sales Order',self.orders[0],200,today(),
                'Synthetic current draft after independent edit')
        current=exceptions.source('Sales Order',self.orders[0],current=True)
        self.assertEqual(current.base_grand_total,200)
        digest=f.db.get_value(access.EXCEPTION,requested['exception'],'document_hash')
        self.assertEqual(digest,exceptions.fingerprint(current))
        self.assertNotEqual(digest,exceptions.fingerprint(old))
        self.assertEqual(f.db.count(access.EXCEPTION,dict(company=self.company,customer=self.customer)),1)

    def test_same_draft_concurrent_submission_consumes_one_exception_once(self):
        from frappe.utils import today,now_datetime
        from payment_recovery.enforcement import access,exceptions
        f=self.f
        config=f.get_doc(access.POLICY,self.config.name)
        config.check_credit_hold=1
        config.save()
        f.get_doc(dict(doctype='Credit Hold Request',name=uuid4().hex,company=self.company,
            customer=self.customer,currency='PKR',requested_action='Hold',request_status='Approved',
            decided_on=now_datetime(),decided_by='Administrator')).db_insert()
        self.reviewer='recovery.qa.sales.race.reviewer@example.invalid'
        user=f.get_doc('User',self.reviewer) if f.db.exists('User',self.reviewer) else f.new_doc('User')
        user.update(dict(email=self.reviewer,first_name='Synthetic Sales Race Reviewer',
            enabled=1,send_welcome_email=0))
        user.set('roles',[dict(role=r) for r in ('Payment Recovery Administrator','Accounts User','Sales User')])
        user.save()
        for allow,value in [('Company',self.company),('Customer',self.customer)]:
            if not f.db.exists('User Permission',dict(user=self.reviewer,allow=allow,for_value=value)):
                f.get_doc(dict(doctype='User Permission',user=self.reviewer,allow=allow,
                    for_value=value,apply_to_all_doctypes=1)).insert()
        requested=exceptions.request_exception('Sales Order',self.orders[0],100,today(),
            'Synthetic one document concurrent exception')
        f.clear_cache(user=self.reviewer)
        f.set_user(self.reviewer)
        exceptions.review_exception(requested['exception'],'Approved','Independent race approval')
        f.set_user('Administrator')
        f.db.commit()
        ctx=multiprocessing.get_context('spawn')
        barrier,results=ctx.Barrier(2),ctx.Queue()
        workers=[ctx.Process(target=submit_same_draft,args=(self.orders[0],barrier,results)) for _ in range(2)]
        for worker in workers:
            worker.start()
        try:
            output=[results.get(timeout=60) for _ in workers]
            self.assertEqual(sorted(output),['ALREADY_SUBMITTED','SUBMITTED'],output)
        finally:
            for worker in workers:
                worker.join(timeout=5)
                if worker.is_alive():
                    worker.terminate()
                    worker.join(timeout=5)
            results.close()
        f.db.rollback()
        self.assertEqual(f.db.get_value(access.EXCEPTION,requested['exception'],'status'),'Used')
        events=f.get_all(access.EVENT,filters=dict(company=self.company,customer=self.customer),
            fields=['outcome','exception','sales_document'])
        self.assertEqual([(r.outcome,r.exception,r.sales_document) for r in events],
            [('EXCEPTION',requested['exception'],self.orders[0])])


if __name__=='__main__':
    unittest.main(verbosity=2)
