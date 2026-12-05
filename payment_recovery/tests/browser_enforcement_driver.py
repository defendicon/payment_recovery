"""Synthetic browser fixture, temporary flags restored, dedicated user disabled."""
import os
from pathlib import Path
import secrets
import subprocess

import frappe
from frappe.utils.password import update_password

from payment_recovery.tests.http_enforcement import SalesEnforcementHTTP


def main():
    case = SalesEnforcementHTTP()
    case.setUpClass()
    user = 'recovery.qa.sales.browser.reviewer@example.invalid'
    password = secrets.token_urlsafe(24)
    try:
        from payment_recovery.tests.metadata import import_metadata
        for metadata in ('report/recovery_sales_decisions/recovery_sales_decisions.json',
                         'workspace/payment_recovery/payment_recovery.json'):
            import_metadata(metadata)
        doc = frappe.get_doc('User', user) if frappe.db.exists('User', user) else frappe.new_doc('User')
        doc.update(dict(email=user, first_name='Synthetic Sales Browser Reviewer', enabled=1,
            user_type='System User', send_welcome_email=0))
        doc.set('roles',[dict(role=r) for r in ('Payment Recovery Administrator','Accounts User','Sales User')])
        doc.save()
        update_password(user,password,logout_all_sessions=False)
        for allow,value in [('Company',case.company),('Customer',case.customer)]:
            if not frappe.db.exists('User Permission',dict(user=user,allow=allow,for_value=value)):
                frappe.get_doc(dict(doctype='User Permission',user=user,allow=allow,
                    for_value=value,apply_to_all_doctypes=1)).insert()
        frappe.db.commit()
        frappe.clear_cache()
        case.test_native_http_submission_blocks_and_rollback_audit_survives_without_accounting_writes()
        result = subprocess.run(['node',str(Path(__file__).with_name('browser_enforcement.cjs'))],
            env=dict(os.environ,PR_QA_SALES_ORDER=case.orders[2],PR_QA_REVIEWER=user,
                     PR_QA_REVIEWER_PASSWORD=password, PR_QA_SALES_COMPANY=case.company,
                     PR_QA_SALES_CUSTOMER=case.customer, PR_QA_BLOCKED_ORDER=case.orders[0]),
            capture_output=True,text=True,timeout=115)
        print((result.stdout+result.stderr).replace(password,'[private QA authentication]'),flush=True)
        if result.returncode:
            raise RuntimeError('Private sales enforcement browser failed')
    finally:
        frappe.db.rollback()
        frappe.set_user('Administrator')
        if frappe.db.exists('User',user):
            frappe.get_doc('User',user).update(dict(enabled=0)).save()
            frappe.db.commit()
        case.tearDownClass()


if __name__=='__main__':
    main()
