"""Repeated supported private migrations, settings/financial hashes and job hooks."""
import hashlib
import json
from pathlib import Path

import frappe
from frappe.migrate import SiteMigration

from payment_recovery.tests.integration_forecasting import guard, ROOT, SITE

JOBS = ('recovery', 'credit', 'installment', 'matching', 'forecast', 'retention', 'communication')


def contents():
    tables = ('Payment Entry', 'Journal Entry', 'Sales Invoice', 'Sales Order',
              'GL Entry', 'Payment Ledger Entry', 'Sales Order Item',
              'Delivery Note', 'Delivery Note Item', 'Sales Invoice Item', 'Recovery Company Settings',
              'Customer Recovery Account', 'Recovery Assignment Log',
              'Recovery Sales Policy', 'Recovery Sales Decision', 'Recovery Sales Exception',
              'Journal Entry Account', 'Payment Entry Reference', 'Recovery Aging Health')
    result = {name: frappe.db.sql(f'SELECT * FROM `tab{name}` ORDER BY name', as_dict=True)
              if frappe.db.table_exists(name) else [] for name in tables}
    result['owner'] = frappe.db.sql(
        "SELECT * FROM tabSingles WHERE doctype='Payment Recovery Settings' ORDER BY field", as_dict=True)
    return hashlib.sha256(json.dumps(result, sort_keys=True, default=str).encode()).hexdigest()


def main():
    guard()
    workspace_source = Path(__file__).resolve().parents[1] / 'payment_recovery/workspace/payment_recovery/payment_recovery.json'
    source_bytes = workspace_source.read_bytes()
    sites = ['recovery-qa.invalid', 'recovery-fresh-phase6.invalid']
    if (ROOT / 'sites' / 'recovery-fresh-phase9.invalid').is_dir():
        sites.append('recovery-fresh-phase9.invalid')
    if (ROOT / 'sites' / 'recovery-fresh-phase10.invalid').is_dir():
        sites.append('recovery-fresh-phase10.invalid')
    for site in sites:
        assert (ROOT / 'sites' / site).is_dir() and site.endswith('.invalid')
        frappe.init(site)
        frappe.connect()
        assert Path(frappe.conf.db_socket).resolve() == ROOT / 'mariadb.sock'
        before = contents()
        frappe.destroy()
        for repeat in range(2):
            SiteMigration(skip_search_index=True).run(site=site)
            assert workspace_source.read_bytes() == source_bytes, 'Migration changed shared workspace source'
            frappe.init(site)
            frappe.connect()
            assert contents() == before, 'Owner/company settings or financial contents changed'
            from payment_recovery.account_identity import inspect_constraint, preflight
            assert inspect_constraint() == 'VALID'
            assert preflight()['duplicate_pairs'] == 0
            from payment_recovery.enforcement.indexes import INDEXES
            from payment_recovery.commitments.indexes import index_columns
            for doctype, name, columns in INDEXES:
                assert index_columns(doctype, name) == columns
            for doctype in ('Recovery Sales Policy','Recovery Sales Decision','Recovery Sales Exception'):
                assert frappe.db.table_exists(doctype) and not frappe.get_meta(doctype).allow_import
                for field in frappe.get_meta(doctype).fields:
                    if field.fieldtype == 'Currency':
                        assert field.options == ('Company:company:default_currency'
                            if doctype == 'Recovery Sales Policy' else 'currency')
            for field in ('sales_order_mode','delivery_note_mode','sales_invoice_mode'):
                assert frappe.get_meta('Recovery Sales Policy').get_field(field).default == 'OFF'
            assert frappe.db.table_exists('Recovery Aging Health')
            health = frappe.get_meta('Recovery Aging Health')
            assert not health.allow_import and not health.allow_rename
            assert health.get_field('company').search_index and health.get_field('customer').search_index
            for field in ('company', 'customer'):
                assert index_columns('Recovery Aging Health', field) == (field,)
            assert all(not perm.get(right) for perm in health.permissions
                       for right in ('create', 'write', 'delete', 'export', 'share'))
            scheduled = set(frappe.get_all('Scheduled Job Type', pluck='method'))
            for report in ('Recovery Collections', 'Recovery Operations', 'Recovery Portfolio',
                           'Recovery Forecast Analytics', 'Recovery Consolidated Analytics',
                           'Recovery Sales Decisions'):
                doc = frappe.get_doc('Report', report)
                assert doc.report_type == 'Script Report' and not doc.prepared_report and not doc.add_total_row
            workspace = frappe.get_doc('Workspace', 'Payment Recovery')
            assert (workspace.type, workspace.link_type, workspace.link_to) == (
                'Link', 'Page', 'payment-recovery-center')
            sidebar = frappe.get_doc('Sidebar', 'Payment Recovery')
            assert [(row.link_type, row.link_to) for row in sidebar.items if row.is_default_module] == [
                ('Page', 'payment-recovery-center')]
            assert any(row.link_to == 'Recovery Consolidated Analytics' for row in workspace.shortcuts)
            for target in ('Recovery Sales Decisions','Recovery Sales Policy','Recovery Sales Exception'):
                assert any(row.link_to == target for row in workspace.shortcuts), target
                assert any(row.get('data',{}).get('shortcut_name') == target
                    for row in json.loads(workspace.content)), target
            assert frappe.db.exists('Page', 'recovery-configuration')
            for name in JOBS:
                assert 'payment_recovery.configuration.jobs.scheduled_' + name + '_cycle' in scheduled
            for old in ('payment_recovery.scheduler.run_recovery_cycle',
                        'payment_recovery.credit.scheduler.scheduled_credit_cycle',
                        'payment_recovery.commitments.generation.scheduled_installment_cycle',
                        'payment_recovery.commitments.matching_scheduler.scheduled_matching_cycle',
                        'payment_recovery.forecasting.scheduler.scheduled_forecast_cycle',
                        'payment_recovery.forecasting.retention.scheduled_retention_cycle',
                        'payment_recovery.communication.automation.scheduled_communication_cycle'):
                assert old not in scheduled, 'Legacy job would run a duplicate cycle'
            # The operational fixture may have enabled QA features and retained
            # data; the other fresh namespaces must remain empty and OFF.
            if site != SITE:
                settings = frappe.get_single('Payment Recovery Settings')
                assert not any(settings.get(field) for field in (
                    'enable_forecasting', 'enable_forecast_snapshots', 'enable_automatic_forecast',
                    'enable_forecast_retention', 'enable_recovery_targets',
                    'enable_behavioral_forecast', 'enable_recurring_forecast'))
                assert not frappe.db.count('Recovery Company Settings')
                assert not frappe.db.count('Customer Recovery Account')
                assert not frappe.db.count('Recovery Sales Policy')
                assert not frappe.db.count('Recovery Aging Health')
            frappe.destroy()
            print('PASS private company migration', site, repeat + 1, flush=True)
    print('PASS',len(sites)*2,'supported migrations; complete settings/financial preservation; seven company jobs with no duplicate legacy registrations')


if __name__ == '__main__':
    main()
