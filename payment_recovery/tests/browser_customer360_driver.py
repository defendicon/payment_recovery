"""Guarded named-user browser fixture; no production or financial writes."""
import secrets

import frappe
from frappe.utils.password import update_password
from payment_recovery.tests.integration_forecasting import guard, setup_fixture
from payment_recovery.tests.integration_customer360 import Customer360Integration
from payment_recovery.tests.browser_company_driver import run


def main():
    guard()
    fixture = setup_fixture()
    baseline = Customer360Integration.contents(None)
    user = 'recovery.qa.browser.statement@example.invalid'
    password = secrets.token_urlsafe(24)
    try:
        doc = frappe.get_doc('User', user) if frappe.db.exists('User', user) else frappe.new_doc('User')
        doc.update(dict(email=user, first_name='Synthetic statement browser', enabled=1,
                        user_type='System User', send_welcome_email=0))
        doc.set('roles', [dict(role=role) for role in ('Payment Recovery Administrator', 'Accounts User')])
        doc.save()
        update_password(user, password, logout_all_sessions=False)
        for allow, value in [('Company', fixture['company']), ('Customer', 'Recovery QA Browser Customer')]:
            if not frappe.db.exists('User Permission', dict(user=user, allow=allow, for_value=value)):
                frappe.get_doc(dict(doctype='User Permission', user=user, allow=allow,
                    for_value=value, apply_to_all_doctypes=1)).insert()
        frappe.db.commit()
        run('browser_customer360.cjs', PR_QA_NAMED_USER=user, PR_QA_NAMED_PASSWORD=password)
    finally:
        frappe.db.rollback()
        frappe.set_user('Administrator')
        if frappe.db.exists('User', user):
            frappe.get_doc('User', user).update(dict(enabled=0)).save()
            frappe.db.commit()
        assert Customer360Integration.contents(None) == baseline, 'Browser changed financials/settings'
        frappe.destroy()


if __name__ == '__main__':
    main()
