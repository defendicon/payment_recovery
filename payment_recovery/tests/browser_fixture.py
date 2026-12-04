"""Provision populated, fictional browser data in guarded private QA only."""
import frappe
from frappe.utils import today, add_days
from payment_recovery.tests.integration_forecasting import setup_fixture, guard


def main():
    guard()
    fixture = setup_fixture()
    company = fixture['company']
    customer = 'Recovery QA Browser Customer'
    if not frappe.db.exists('Customer',customer):
        frappe.get_doc(dict(doctype='Customer',customer_name=customer,customer_type='Company',
            customer_group='Recovery QA Customers',territory='All Territories')).insert()
    account = frappe.db.get_value('Customer Recovery Account',dict(company=company,customer=customer),'name')
    if not account:
        account = frappe.get_doc(dict(doctype='Customer Recovery Account',company=company,customer=customer,
            recovery_key=company+'::'+customer,assigned_user=fixture['officer'],outstanding_balance=1000)).insert().name
    for user in frappe.get_all('User',filters={'name':['like','recovery.qa.%@example.invalid']},pluck='name'):
        if user == 'recovery.qa.http.partial@example.invalid':
            continue
        if not frappe.db.exists('User Permission',dict(user=user,allow='Customer',for_value=customer)):
            frappe.get_doc(dict(doctype='User Permission',user=user,allow='Customer',for_value=customer,
                apply_to_all_doctypes=1)).insert()
    marker = 'SYNTHETIC browser receivable fixture; no production records'
    if not frappe.db.exists('Journal Entry',dict(user_remark=marker,docstatus=1)):
        cash=frappe.db.get_value('Account',dict(company=company,account_type='Cash',is_group=0),'name')
        cost_center=frappe.db.get_value('Company',company,'cost_center')
        doc=frappe.get_doc(dict(doctype='Journal Entry',company=company,posting_date=today(),
            voucher_type='Journal Entry',user_remark=marker,accounts=[
                dict(account=fixture['receivable_account'],party_type='Customer',party=customer,
                    debit_in_account_currency=1000,cost_center=cost_center),
                dict(account=cash,credit_in_account_currency=1000,cost_center=cost_center)]))
        doc.insert();doc.submit()
    settings=frappe.get_single('Payment Recovery Settings')
    settings.enable_advanced_commitments=1
    settings.enable_multiple_commitments=1
    settings.save()
    from payment_recovery.commitments.service import validate_request,create_commitment
    title='Synthetic browser payment promise'
    if not frappe.db.exists('Customer Payment Commitment',dict(customer=customer,commitment_title=title)):
        request=validate_request(title,'GENERAL_RECOVERY',250,add_days(today(),2))
        create_commitment(account,request)
    if not frappe.db.exists('Recovery Target',dict(company=company,target_scope='Customer',customer=customer,
            from_date=today(),target_status='Active')):
        frappe.get_doc(dict(doctype='Recovery Target',company=company,target_scope='Customer',customer=customer,
            from_date=today(),to_date=add_days(today(),29),target_amount=500,target_status='Active')).insert()
    frappe.db.commit()
    print('PASS: populated browser fixture, standard synthetic journal, authorized promise and target')
    frappe.destroy()


if __name__ == '__main__':
    main()
