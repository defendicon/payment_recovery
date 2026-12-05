"""Real loopback sales HTTP/rollback/native scopes; only private synthetic QA."""
import hashlib
import json
import secrets
import unittest
from urllib.parse import quote

import requests
import frappe
from frappe.utils import today

from payment_recovery.enforcement import access
from payment_recovery.tests.concurrency_forecasting import connect_qa

BASE = 'http://127.0.0.1:18091'


class SalesEnforcementHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        connect_qa()
        cls.company = 'Recovery Sales Enforcement QA'
        name = frappe.db.get_value(access.POLICY, {'company':cls.company}, 'name')
        if not name:
            raise RuntimeError('Run guarded native/concurrency enforcement fixtures first')
        cls.config = frappe.get_doc(access.POLICY, name)
        cls.flags = {f:cls.config.get(f) for f in ('sales_order_mode','check_approved_limit','require_approved_limit')}
        cls.config.update(dict(sales_order_mode='Block',check_approved_limit=0,require_approved_limit=1))
        cls.config.save()
        cls.tokens,cls.users={},{}
        cls.customer=frappe.get_doc(dict(doctype='Customer',customer_name='Recovery Sales HTTP '+frappe.generate_hash(length=10),
            customer_type='Company',customer_group='Recovery QA Customers',territory='All Territories')).insert().name
        for label in ('writer','reviewer','foreign','disabled'):
            email='recovery.qa.sales.'+label+'@example.invalid'
            doc=frappe.get_doc('User',email) if frappe.db.exists('User',email) else frappe.new_doc('User')
            doc.update(dict(email=email,first_name='Synthetic Sales '+label,enabled=1,send_welcome_email=0,
                api_key=secrets.token_hex(12),api_secret=secrets.token_hex(24)))
            doc.set('roles',[dict(role=r) for r in ('Payment Recovery Administrator','Accounts User','Sales User')])
            doc.save()
            cls.users[label]=email
            cls.tokens[label]='token '+doc.api_key+':'+doc.get_password('api_secret')
            company=frappe.db.get_single_value('Payment Recovery Settings','company') if label=='foreign' else cls.company
            for allow,value in [('Company',company),('Customer',cls.customer)]:
                if not frappe.db.exists('User Permission',dict(user=email,allow=allow,for_value=value)):
                    frappe.get_doc(dict(doctype='User Permission',user=email,allow=allow,for_value=value,apply_to_all_doctypes=1)).insert()
            if label=='disabled':
                doc.enabled=0
                doc.save()
            frappe.clear_cache(user=email)
        code='QA-Sales-HTTP-'+frappe.generate_hash(length=10)
        frappe.get_doc(dict(doctype='Item',item_code=code,item_name=code,item_group='All Item Groups',
            stock_uom='Nos',is_stock_item=0)).insert()
        cls.orders=[]
        for _ in range(4):
            order=frappe.get_doc(dict(doctype='Sales Order',company=cls.company,customer=cls.customer,
                transaction_date=today(),delivery_date=today(),currency='PKR',conversion_rate=1,
                selling_price_list='Standard Selling',plc_conversion_rate=1,
                items=[dict(item_code=code,qty=1,rate=100,delivery_date=today())])).insert()
            cls.orders.append(order.name)
        # Native status endpoint must also cover an already submitted, closed
        # order. Setup occurs OFF; only the synthetic policy is changed.
        cls.config.sales_order_mode='OFF'
        cls.config.save()
        order.submit()
        order.update_status('Closed')
        cls.config.sales_order_mode='Block'
        cls.config.save()
        frappe.db.commit()
        cls.baseline=cls.contents()

    @classmethod
    def contents(cls):
        rows={dt:frappe.db.sql('SELECT * FROM `tab'+dt+'` ORDER BY name',as_dict=True)
            for dt in ('Payment Entry','Journal Entry','Sales Invoice','Sales Order','GL Entry','Payment Ledger Entry')}
        rows['Sales Order']=[r for r in rows['Sales Order'] if r.name not in cls.orders]
        rows['owner']=frappe.db.sql("SELECT * FROM tabSingles WHERE doctype='Payment Recovery Settings' ORDER BY field",as_dict=True)
        return hashlib.sha256(json.dumps(rows,sort_keys=True,default=str).encode()).hexdigest()

    @classmethod
    def tearDownClass(cls):
        try:
            frappe.db.rollback()
            frappe.set_user('Administrator')
            config=frappe.get_doc(access.POLICY,cls.config.name)
            config.update(cls.flags)
            config.save()
            frappe.db.commit()
            assert cls.contents()==cls.baseline,'Existing full accounting/settings contents changed'
        finally:
            frappe.db.rollback()
            frappe.destroy()

    def request(self,label,path,method='GET',**kw):
        headers={'Accept':'application/json'}
        if label:
            headers['Authorization']=self.tokens[label]
        return requests.request(method,BASE+path,headers=headers,timeout=20,**kw)

    def method(self,label,name,method='GET',**args):
        return self.request(label,'/api/method/payment_recovery.enforcement.'+name,method,
            **({'params':args} if method=='GET' else {'data':args}))

    def test_metadata_rejects_guest_disabled_and_other_company_without_hidden_financials(self):
        args=dict(sales_doctype='Sales Order',sales_document=self.orders[0])
        response=self.method('writer','api.get_document_state',**args)
        self.assertEqual(response.status_code,200,response.text[:250])
        state=response.json()['message']
        self.assertEqual((state['mode'],state['can_request']),('Block',True))
        self.assertNotIn('exposure',state)
        for user in ('foreign','disabled',None):
            self.assertIn(self.method(user,'api.get_document_state',**args).status_code,(401,403))
        native='/api/resource/'+quote(access.POLICY,safe='')+'/'+self.config.name
        self.assertEqual(self.request('writer',native).status_code,200)
        self.assertEqual(self.request('foreign',native).status_code,403)

    def test_native_http_submission_blocks_and_rollback_audit_survives_without_accounting_writes(self):
        doc=frappe.get_doc('Sales Order',self.orders[0]).as_dict()
        response=self.request('writer','/api/method/frappe.client.submit','POST',data={'doc':json.dumps(doc,default=str)})
        self.assertEqual(response.status_code,417,response.text[:250])
        self.assertIn('NO_APPROVED_LIMIT',response.text)
        frappe.db.rollback()
        self.assertEqual(frappe.db.get_value('Sales Order',self.orders[0],'docstatus'),0)
        rows=frappe.get_all(access.EVENT,filters={'sales_document':self.orders[0],
            'company':self.company,'customer':self.customer},fields=['name','outcome'])
        self.assertEqual([r.outcome for r in rows],['BLOCK'])
        path='/api/resource/'+quote(access.EVENT,safe='')+'/'+rows[0].name
        self.assertEqual(self.request('writer',path).status_code,200)
        self.assertEqual(self.request('foreign',path).status_code,403)
        self.assertEqual(self.request('writer',path,'PUT',json={'outcome':'ALLOW'}).status_code,403)
        self.assertEqual(self.request('writer',path,'DELETE').status_code,403)
        self.assertEqual(self.contents(),self.baseline)

    def test_monitor_requires_current_management_company_and_customer_sources(self):
        args=dict(sales_doctype='Sales Order',sales_document=self.orders[0])
        response=self.method('writer','api.monitor_document',**args)
        self.assertEqual(response.status_code,200,response.text[:250])
        result=response.json()['message']
        self.assertEqual(result['status'],'CURRENT_STORED_POSITION')
        self.assertEqual(result['facts']['total_credit_exposure'],100)
        self.assertEqual(result['decision']['reasons'],['NO_APPROVED_LIMIT'])
        for label in ('foreign','disabled',None):
            self.assertIn(self.method(label,'api.monitor_document',**args).status_code,(401,403))
        self.assertEqual(self.contents(),self.baseline)

    def test_http_maker_checker_and_draft_policy_tampering(self):
        args=dict(sales_doctype='Sales Order',sales_document=self.orders[1],maximum_exposure=100,
            valid_until=today(),reason='Synthetic HTTP bounded exception')
        self.assertEqual(self.method('writer','exceptions.request_exception',**args).status_code,403)
        response=self.method('writer','exceptions.request_exception','POST',**args)
        self.assertEqual(response.status_code,200,response.text[:250])
        exception=response.json()['message']['exception']
        self.assertEqual(self.method('writer','exceptions.review_exception','POST',exception=exception,
            decision='Approved',reason='Self review must fail').status_code,417)
        response=self.method('reviewer','exceptions.review_exception','POST',exception=exception,
            decision='Approved',reason='Independent HTTP approval')
        self.assertEqual(response.status_code,200,response.text[:250])
        doc=frappe.get_doc('Sales Order',self.orders[1]).as_dict()
        response=self.request('writer','/api/method/frappe.client.submit','POST',data={'doc':json.dumps(doc,default=str)})
        self.assertEqual(response.status_code,200,response.text[:250])
        frappe.db.rollback()
        self.assertEqual(frappe.db.get_value(access.EXCEPTION,exception,'status'),'Used')
        path='/api/resource/'+quote(access.EXCEPTION,safe='')+'/'+exception
        self.assertEqual(self.request('writer',path,'PUT',json={'status':'Approved'}).status_code,403)
        response=self.request('writer','/api/method/frappe.share.add','POST',data=dict(
            doctype=access.EXCEPTION,name=exception,user=self.users['foreign'],read=1))
        self.assertIn(response.status_code,(403,417))

    def test_scoped_history_native_report_unknown_limit_and_export_denial(self):
        filters=dict(company=self.company,customer=self.customer)
        response=self.method('writer','reporting.get_history',filters=json.dumps(filters))
        self.assertEqual(response.status_code,200,response.text[:250])
        data=response.json()['message']
        self.assertEqual(data['total_rows'],2)
        self.assertEqual({r['outcome'] for r in data['records']},{'BLOCK','EXCEPTION'})
        self.assertTrue(all(r['approved_limit'] is None for r in data['records']))
        for label in ('foreign','disabled',None):
            self.assertIn(self.method(label,'reporting.get_history',filters=json.dumps(filters)).status_code,(401,403))
        response=self.request('writer','/api/method/frappe.desk.query_report.run',params=dict(
            report_name='Recovery Sales Decisions',filters=json.dumps(filters),ignore_prepared_report=1))
        self.assertEqual(response.status_code,200,response.text[:250])
        self.assertEqual(len(response.json()['message']['result']),2)
        response=self.request('writer','/api/method/frappe.desk.query_report.export_query',params=dict(
            report_name='Recovery Sales Decisions',filters=json.dumps(filters),file_format_type='CSV'))
        self.assertEqual(response.status_code,403,response.text[:250])

    def test_status_endpoint_reopen_blocks_atomically_and_close_stays_available(self):
        path='/api/method/erpnext.selling.doctype.sales_order.sales_order.update_status'
        args=dict(status='Draft',name=self.orders[3])
        self.assertEqual(self.request('writer',path,params=args).status_code,403)
        self.assertEqual(self.request('foreign',path,'POST',data=args).status_code,403)
        response=self.request('writer',path,'POST',data=args)
        self.assertEqual(response.status_code,417,response.text[:250])
        self.assertIn('NO_APPROVED_LIMIT',response.text)
        frappe.db.rollback()
        self.assertEqual(frappe.db.get_value('Sales Order',self.orders[3],'status'),'Closed')
        rows=frappe.get_all(access.EVENT,filters=dict(company=self.company,customer=self.customer,
            sales_document=self.orders[3]),fields=['outcome','action','exposure'])
        self.assertEqual([(r.outcome,r.action,r.exposure) for r in rows],[('BLOCK','status_reopen',200)])
        response=self.request('writer',path,'POST',data=dict(status='Closed',name=self.orders[1]))
        self.assertEqual(response.status_code,200,response.text[:250])
        self.assertEqual(self.contents(),self.baseline)

    def test_z_native_bulk_submission_returns_failed_source_and_rolls_back(self):
        path='/api/method/frappe.desk.doctype.bulk_update.bulk_update.submit_cancel_or_update_docs'
        response=self.request('writer',path,'POST',data=dict(doctype='Sales Order',
            docnames=json.dumps([self.orders[2]]),action='submit'))
        self.assertEqual(response.status_code,200,response.text[:250])
        self.assertEqual(response.json()['message'],[self.orders[2]])
        frappe.db.rollback()
        self.assertEqual(frappe.db.get_value('Sales Order',self.orders[2],'docstatus'),0)
        rows=frappe.get_all(access.EVENT,filters=dict(company=self.company,customer=self.customer,
            sales_document=self.orders[2]),fields=['outcome','action'])
        self.assertEqual([(r.outcome,r.action) for r in rows],[('BLOCK','on_submit')])
        self.assertEqual(self.contents(),self.baseline)


if __name__=='__main__':
    unittest.main(verbosity=2)
