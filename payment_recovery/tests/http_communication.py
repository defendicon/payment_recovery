"""Real loopback HTTP scope checks; guarded synthetic site, no compose/send."""
import json
import secrets
import unittest
from uuid import uuid4
from urllib.parse import quote
import frappe
from frappe.utils import today
from payment_recovery.tests.integration_forecasting import guard
from payment_recovery.tests import http_forecasting
from payment_recovery.communication import service as s


class CommunicationHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        http_forecasting.ForecastHTTPTests.setUpClass()
        cls.fixture=http_forecasting.ForecastHTTPTests.fixture;cls.tokens=http_forecasting.ForecastHTTPTests.tokens;cls.users=http_forecasting.ForecastHTTPTests.users
        cls.helper=http_forecasting.ForecastHTTPTests()
        cls.config=s.get_policy(cls.fixture['company'])
        cls.previous={f:cls.config.get(f) for f in ('enabled','enable_external_delivery','enable_internal_tasks','enable_escalation','enable_event_automation','quiet_start','quiet_end','daily_limit','cooldown_minutes')}
        cls.config.update(dict(enabled=1,enable_external_delivery=0,enable_internal_tasks=0,enable_escalation=0,enable_event_automation=0))
        cls.config.save()
        officer=frappe.get_doc('User',cls.fixture['officer'])
        officer.api_key=secrets.token_hex(12);officer.api_secret=secrets.token_hex(24);officer.save()
        cls.tokens['assigned']='token '+officer.api_key+':'+officer.get_password('api_secret')
        email='recovery.qa.http.legacy.manager@example.invalid'
        legacy=frappe.get_doc('User',email) if frappe.db.exists('User',email) else frappe.new_doc('User')
        legacy.update(dict(email=email,first_name='Synthetic legacy manager',enabled=1,send_welcome_email=0,
            api_key=secrets.token_hex(12),api_secret=secrets.token_hex(24)))
        legacy.set('roles',[dict(role='Accounts Manager')]);legacy.save()
        cls.tokens['legacy']='token '+legacy.api_key+':'+legacy.get_password('api_secret')
        for allow,value in [('Company',cls.fixture['company'])]+[('Customer',c) for c in cls.fixture['scope_customers']]:
            if not frappe.db.exists('User Permission',dict(user=email,allow=allow,for_value=value)):
                frappe.get_doc(dict(doctype='User Permission',user=email,allow=allow,for_value=value,apply_to_all_doctypes=1)).insert()
        cls.messages=[];cls.contacts=[];cls.receivables=[]
        company=cls.fixture['company']
        for customer,account in zip(cls.fixture['customers'],cls.fixture['accounts']):
            doc=frappe.get_doc('Customer',customer);doc.mobile_no='+923001234567';doc.save()
            cls.contacts.append(doc.customer_primary_contact)
            marker='SYNTHETIC communication HTTP receivable '+customer
            if not frappe.db.exists('Journal Entry',dict(user_remark=marker,docstatus=1)):
                cash=frappe.db.get_value('Account',dict(company=company,account_type='Cash',is_group=0),'name')
                cc=frappe.db.get_value('Company',company,'cost_center')
                journal=frappe.get_doc(dict(doctype='Journal Entry',company=company,posting_date=today(),
                    voucher_type='Journal Entry',user_remark=marker,accounts=[
                        dict(account=cls.fixture['receivable_account'],party_type='Customer',party=customer,debit_in_account_currency=1000,cost_center=cc),
                        dict(account=cash,credit_in_account_currency=1000,cost_center=cc)]))
                journal.insert();journal.submit()
            cls.receivables.append(frappe.db.get_value('Journal Entry',dict(user_remark=marker,docstatus=1),'name'))
            frappe.set_user(cls.fixture['manager'])
            template=frappe.get_doc(dict(doctype=s.TEMPLATE,company=company,title='Synthetic HTTP '+uuid4().hex,
                event_type='Manual',channel='WhatsApp',language='English',message_template='Synthetic HTTP {customer_name}')).insert()
            frappe.set_user('Administrator');s.approve_template(template.name)
            s.record_contact(account,'WhatsApp','mobile_no',1,0,'Synthetic HTTP contact consent')
            cls.messages.append(s.create_manual_draft(account,template.name,uuid4().hex)['message'])
        # Dedicated scoped-contact deny fixture with an additional outside party.
        outsider='Recovery QA Outside Contact Customer'
        if not frappe.db.exists('Customer',outsider):
            frappe.get_doc(dict(doctype='Customer',customer_name=outsider,customer_type='Company',
                customer_group='Recovery QA Customers',territory='All Territories')).insert()
        cls.mixed=frappe.get_doc(dict(doctype='Contact',first_name='Synthetic mixed contact '+uuid4().hex,
            links=[dict(link_doctype='Customer',link_name=cls.fixture['customers'][0]),
                   dict(link_doctype='Customer',link_name=outsider)])).insert().name
        frappe.clear_cache();frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        frappe.set_user('Administrator');frappe.db.rollback();cls.config.reload();cls.config.update(cls.previous)
        cls.config.save()
        # Standard cancellation of precisely these fictional test journals keeps
        # other suites' starting receivables unchanged. No ledger SQL/deletion.
        for name in cls.receivables:
            if name and frappe.db.get_value('Journal Entry',name,'docstatus')==1:
                frappe.get_doc('Journal Entry',name).cancel()
        frappe.db.commit();frappe.destroy()

    def request(self,label,path,**kwargs):return self.helper.request(label,path,**kwargs)
    def doc(self,label,doctype,name):return self.helper.doc(label,doctype,name)
    def api(self,label,endpoint,**kwargs):return self.request(label,'/api/method/payment_recovery.communication.'+endpoint,**kwargs)

    def test_01_native_partial_scope_list_and_direct_agree(self):
        self.assertEqual(self.doc('partial',s.MESSAGE,self.messages[0]).status_code,200)
        self.assertEqual(self.doc('partial',s.MESSAGE,self.messages[1]).status_code,403)
        response=self.request('partial','/api/resource/'+quote(s.MESSAGE),params={
            'fields':json.dumps(['name']),'filters':json.dumps([['name','in',self.messages]])})
        self.assertEqual(response.status_code,200)
        self.assertEqual([row['name'] for row in response.json()['data']],self.messages[:1])
        self.assertEqual(self.api('partial','center.get_center',params={'customer':self.fixture['customers'][1]}).status_code,403)

    def test_02_roles_assignment_and_disabled_auth(self):
        for label in ('assigned','supervisor','auditor','full','legacy'):
            self.assertEqual(self.doc(label,s.MESSAGE,self.messages[0]).status_code,200,label)
        for label in ('none','officer','disabled'):
            self.assertIn(self.doc(label,s.MESSAGE,self.messages[0]).status_code,(401,403),label)
        self.assertEqual(self.doc('assigned',s.POLICY,self.config.name).status_code,403)
        self.assertEqual(self.doc('legacy',s.POLICY,self.config.name).status_code,403)
        self.assertEqual(self.api('legacy','center.get_center').status_code,200)
        self.assertEqual(self.api('auditor','service.create_manual_draft',method='POST',json={
            'recovery_account':self.fixture['accounts'][0],'template':'SYNTHETIC-MISSING','request_id':uuid4().hex}).status_code,403)

    def test_03_native_mutation_export_share_and_forgery_denied(self):
        path='/api/resource/'+quote(s.MESSAGE)+'/'+quote(self.messages[0])
        self.assertEqual(self.request('full',path,method='PUT',json={'status':'Sent'}).status_code,403)
        self.assertEqual(self.request('full',path,method='DELETE').status_code,403)
        self.assertEqual(self.request('full','/api/resource/'+quote(s.MESSAGE),method='POST',json={
            'company':self.fixture['company'],'customer':self.fixture['customers'][0],
            'recovery_account':self.fixture['accounts'][0],'status':'Sent'}).status_code,403)
        self.assertEqual(self.request('full','/api/method/frappe.share.add',method='POST',data={
            'doctype':s.MESSAGE,'name':self.messages[0],'user':self.fixture['officer'],'read':1}).status_code,403)
        self.assertEqual(self.request('full','/api/method/frappe.desk.reportview.export_query',params={
            'doctype':s.MESSAGE,'file_format_type':'CSV','fields':json.dumps(['name','message_body'])}).status_code,403)

    def test_04_assigned_officer_native_contact_scope_and_consent(self):
        self.assertTrue(self.contacts[0])
        self.assertEqual(self.doc('assigned','Contact',self.contacts[0]).status_code,200)
        self.assertEqual(self.doc('assigned','Contact',self.mixed).status_code,403)
        response=self.request('assigned','/api/resource/Contact',params={
            'fields':json.dumps(['name']),'filters':json.dumps([['name','in',[self.contacts[0],self.mixed]]])})
        self.assertEqual(response.status_code,200)
        self.assertEqual([r['name'] for r in response.json()['data']],[self.contacts[0]])
        self.assertEqual(self.api('assigned','service.record_contact',method='POST',json=dict(
            recovery_account=self.fixture['accounts'][0],channel='WhatsApp',contact_field='mobile_no',
            consented=1,opted_out=0,reason='Synthetic restricted officer consent')).status_code,200)
        self.assertEqual(self.request('assigned','/api/resource/Contact/'+quote(self.contacts[0]),
            method='PUT',json={'first_name':'Unauthorized'}).status_code,403)

    def test_05_legacy_share_cannot_bypass_recovery_or_contact_scope(self):
        shares=[];guard();frappe.set_user('Administrator')
        try:
            for doctype,name,user in [(s.MESSAGE,self.messages[1],self.users['partial']),
                    ('Contact',self.mixed,self.fixture['officer'])]:
                share=frappe.get_doc(dict(doctype='DocShare',share_doctype=doctype,share_name=name,
                    user=user,read=1,share=0,write=0,everyone=0))
                share.name=frappe.generate_hash(length=10);share.db_insert();shares.append(share.name)
            frappe.db.commit()
            self.assertEqual(self.doc('partial',s.MESSAGE,self.messages[1]).status_code,403)
            self.assertEqual(self.doc('assigned','Contact',self.mixed).status_code,403)
            self.assertEqual(self.request('assigned','/api/resource/Contact').status_code,403)
        finally:
            # Remove only these fabricated QA legacy shares, not business data.
            frappe.db.delete('DocShare',{'name':['in',shares]});frappe.db.commit()

    def test_06_post_only_and_disabled_external_queue(self):
        self.assertEqual(self.api('full','service.queue_manual',params={'message':self.messages[0]}).status_code,403)
        response=self.api('full','service.queue_manual',method='POST',json={'message':self.messages[0]})
        self.assertEqual(response.status_code,417)
        self.assertEqual(frappe.db.get_value(s.MESSAGE,self.messages[0],'status'),'Draft')

    def test_07_guest_signed_http_callback_and_replay(self):
        import hashlib,hmac,time,requests
        from payment_recovery.communication.outbox import dispatch_one
        from payment_recovery.tests.http_forecasting import BASE
        frappe.set_user('Administrator');self.config.reload()
        old_secret=self.config.get_password('webhook_secret',raise_exception=False)
        secret='synthetic-http-webhook-'+uuid4().hex
        try:
            self.config.enable_external_delivery=1;self.config.webhook_secret=secret
            self.config.quiet_start=None;self.config.quiet_end=None;self.config.daily_limit=100;self.config.cooldown_minutes=0
            self.config.save();frappe.db.commit()
            response=self.api('full','service.queue_manual',method='POST',json={'message':self.messages[0]})
            self.assertEqual(response.status_code,200)
            self.assertEqual(dispatch_one(self.messages[0])['status'],'SENT')
            document=frappe.get_doc(s.MESSAGE,self.messages[0])
            body=json.dumps(dict(message=document.name,event_key=document.event_key,
                provider_reference=document.provider_reference,status='Delivered'),separators=(',',':')).encode()
            stamp=str(int(time.time()));nonce=uuid4().hex
            signature=hmac.new(secret.encode(),stamp.encode()+b'.'+nonce.encode()+b'.'+body,hashlib.sha256).hexdigest()
            headers={'Content-Type':'application/json','X-Recovery-Timestamp':stamp,
                'X-Recovery-Nonce':nonce,'X-Recovery-Signature':signature}
            url=BASE+'/api/method/payment_recovery.communication.webhook.receive?configuration='+self.config.name
            response=requests.post(url,headers=headers,data=body,timeout=20)
            self.assertEqual(response.status_code,200,response.json().get('exception'))
            self.assertEqual(response.json()['message']['status'],'RECORDED')
            response=requests.post(url,headers=headers,data=body,timeout=20)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()['message']['status'],'DUPLICATE')
            response=requests.post(url,headers={**headers,'X-Recovery-Signature':'0'*64},data=body,timeout=20)
            self.assertEqual(response.status_code,403)
            frappe.db.rollback()
            self.assertEqual(frappe.get_doc(s.MESSAGE,document.name).status,'Delivered')
        finally:
            frappe.db.rollback();self.config.reload();self.config.enable_external_delivery=0
            self.config.webhook_secret=old_secret or '';self.config.save();frappe.db.commit()


if __name__=='__main__':
    guard();unittest.main(verbosity=2)
