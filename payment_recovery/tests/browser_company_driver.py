"""Guarded browser fixtures with activation restoration and ephemeral real login.

Requires the private Playwright/runtime/admin-password environment described in the
private QA checkpoint. Never runs a general worker or external messaging provider.
"""
import os
from pathlib import Path
import secrets
import subprocess

import frappe
from frappe.utils.password import update_password

from payment_recovery.tests.integration_forecasting import guard
from payment_recovery.tests.integration_company_jobs import CompanyJobIntegration
from payment_recovery.tests.http_company_scope import CompanyScopeHTTPTests
from payment_recovery.tests.metadata import import_metadata


def run(script, **private_environment):
    result = subprocess.run(['node', str(Path(__file__).with_name(script))],
        env=dict(os.environ, **private_environment), timeout=120, capture_output=True, text=True)
    output = result.stdout + result.stderr
    for key, value in private_environment.items():
        if 'PASSWORD' in key or 'TOKEN' in key:
            output = output.replace(value, '[private QA authentication]')
    print(output, flush=True)
    if result.returncode:
        raise RuntimeError('Private company browser failed: ' + script)


def main():
    guard()
    case = CompanyJobIntegration()
    case.setUpClass()
    try:
        for metadata in ('report/recovery_consolidated_analytics/recovery_consolidated_analytics.json',
                         'page/recovery_configuration/recovery_configuration.json',
                         'sidebar/payment_recovery/payment_recovery.json',
                         'workspace/payment_recovery/payment_recovery.json'):
            import_metadata(metadata)
        frappe.db.commit()
        frappe.clear_cache()
        run('browser_company_forecast.cjs')
        run('browser_company_customer360.cjs')
    finally:
        case.tearDownClass()

    case = CompanyScopeHTTPTests()
    case.setUpClass()
    user = 'recovery.qa.browser.company@example.invalid'
    password = secrets.token_urlsafe(24)
    try:
        doc = frappe.get_doc('User', user) if frappe.db.exists('User', user) else frappe.new_doc('User')
        doc.update(dict(email=user, first_name='Synthetic company browser', enabled=1,
                        user_type='System User', send_welcome_email=0))
        doc.set('roles', [dict(role=role) for role in ('Payment Recovery Administrator', 'Accounts User')])
        doc.save()
        update_password(user, password, logout_all_sessions=False)
        for allow, value in [('Company', case.other), ('Customer', case.customer)]:
            if not frappe.db.exists('User Permission', dict(user=user, allow=allow, for_value=value)):
                frappe.get_doc(dict(doctype='User Permission', user=user, allow=allow,
                    for_value=value, apply_to_all_doctypes=1)).insert()
        frappe.db.commit()
        frappe.clear_cache()
        run('browser_company_selector.cjs', PR_QA_NAMED_USER=user, PR_QA_NAMED_PASSWORD=password)
    finally:
        frappe.db.rollback()
        frappe.set_user('Administrator')
        if frappe.db.exists('User', user):
            frappe.get_doc('User', user).update(dict(enabled=0)).save()
            frappe.db.commit()
        case.tearDownClass()


if __name__ == '__main__':
    main()
