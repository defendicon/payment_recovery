"""Retained fictional Phase6 browser fixtures, private synthetic site only."""
import frappe
from frappe.utils import today
from payment_recovery.tests.integration_forecasting import guard,setup_fixture,ROOT
from payment_recovery.communication import service


def main():
    guard();fixture=setup_fixture();company=fixture['company']
    customer='Recovery QA Communication Browser'
    if not frappe.db.exists('Customer',customer):
        frappe.get_doc(dict(doctype='Customer',customer_name=customer,customer_type='Company',
            customer_group='Recovery QA Customers',territory='All Territories',
            mobile_no='+923001234567',email_id='communication.browser@example.invalid')).insert()
    account=frappe.db.get_value('Customer Recovery Account',dict(company=company,customer=customer),'name')
    if not account:
        account=frappe.get_doc(dict(doctype='Customer Recovery Account',company=company,customer=customer,
            recovery_key=company+'::'+customer,assigned_user=fixture['officer'],outstanding_balance=500)).insert().name
    for user in frappe.get_all('User',filters={'name':['like','recovery.qa.%@example.invalid']},pluck='name'):
        if user=='recovery.qa.http.partial@example.invalid':continue
        if not frappe.db.exists('User Permission',dict(user=user,allow='Customer',for_value=customer)):
            frappe.get_doc(dict(doctype='User Permission',user=user,allow='Customer',for_value=customer,
                apply_to_all_doctypes=1)).insert()
    marker='SYNTHETIC communication browser receivable'
    if not frappe.db.exists('Journal Entry',dict(user_remark=marker,docstatus=1)):
        cash=frappe.db.get_value('Account',dict(company=company,account_type='Cash',is_group=0),'name')
        cost_center=frappe.db.get_value('Company',company,'cost_center')
        journal=frappe.get_doc(dict(doctype='Journal Entry',company=company,posting_date=today(),
            voucher_type='Journal Entry',user_remark=marker,accounts=[
                dict(account=fixture['receivable_account'],party_type='Customer',party=customer,
                    debit_in_account_currency=500,cost_center=cost_center),
                dict(account=cash,credit_in_account_currency=500,cost_center=cost_center)]))
        journal.insert();journal.submit()
    frappe.set_user(fixture['manager'])
    if not frappe.db.exists(service.POLICY,{'company':company}):
        frappe.get_doc(dict(doctype=service.POLICY,company=company,enabled=1,provider='Mock',
            timezone='UTC',quiet_start='22:00',quiet_end='08:00',daily_limit=2,
            cooldown_minutes=1440,max_attempts=3)).insert()
    title='Synthetic Browser Manual Reminder'
    template=frappe.db.get_value(service.TEMPLATE,{'company':company,'title':title},'name')
    if not template:
        template=frappe.get_doc(dict(doctype=service.TEMPLATE,company=company,title=title,
            event_type='Manual',channel='WhatsApp',language='English',
            message_template='Dear {customer_name}, outstanding {currency} {outstanding}.')).insert().name
        frappe.set_user('Administrator');service.approve_template(template);frappe.set_user(fixture['manager'])
    service.record_contact(account,'WhatsApp','mobile_no',1,0,'Synthetic browser consent; no actual send')
    from payment_recovery.commitments import service as commitments
    if not frappe.db.exists('Customer Payment Commitment',dict(recovery_account=account,
            commitment_title='Synthetic communication browser context promise')):
        settings=frappe.get_single('Payment Recovery Settings')
        if settings.enable_payment_matching:
            raise RuntimeError('Private advanced browser fixture requires legacy matching OFF')
        original_advanced=settings.enable_advanced_commitments
        settings.enable_advanced_commitments=1
        settings.save()
        try:
            request=commitments.validate_request('Synthetic communication browser context promise','GENERAL_RECOVERY','0.01',today())
            commitments.create_commitment(account,request)
        finally:
            settings.enable_advanced_commitments=original_advanced
            settings.save()
    from payment_recovery.communication.escalation import RULE
    if not frappe.db.exists(RULE,dict(company=company,title='Synthetic Browser Inactivity Escalation')):
        frappe.get_doc(dict(doctype=RULE,company=company,title='Synthetic Browser Inactivity Escalation',
            disabled=0,event_type='Inactivity',min_age_days=0,min_outstanding=100,
            min_missed_promises=0,inaction_days=0,due_within_days=3,priority='Any',risk_severity='Any',
            escalation_owner=fixture['manager'],sla_hours=24,reminder_hours=24)).insert()
    frappe.set_user('Administrator')
    # Dedicated read-only browser login; private password file is never tracked.
    import os,secrets
    from frappe.utils.password import update_password
    user='recovery.qa.http.auditor@example.invalid'
    auditor=frappe.get_doc('User',user) if frappe.db.exists('User',user) else frappe.new_doc('User')
    auditor.update(dict(email=user,first_name='Synthetic communication auditor',enabled=1,send_welcome_email=0))
    auditor.set('roles',[dict(role='Payment Recovery Auditor'),dict(role='Payment Recovery Master Reader')]);auditor.save()
    for allow,value in [('Company',company)]+[('Customer',c) for c in frappe.get_all(
            'Customer Recovery Account',filters={'company':company},pluck='customer')]:
        if not frappe.db.exists('User Permission',dict(user=user,allow=allow,for_value=value)):
            frappe.get_doc(dict(doctype='User Permission',user=user,allow=allow,for_value=value,apply_to_all_doctypes=1)).insert()
    password_path=ROOT/'qa_auditor_password'
    if not password_path.exists():
        handle=os.open(password_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(handle,'w') as output:output.write(secrets.token_urlsafe(32)+'\n')
    update_password(user,password_path.read_text().strip())
    frappe.reload_doc('payment_recovery','page','recovery_communication_center',force=True)
    frappe.clear_cache();frappe.db.commit();frappe.destroy()
    print('PASS: retained synthetic communication browser fixture; external/internal delivery OFF')


if __name__=='__main__':main()
