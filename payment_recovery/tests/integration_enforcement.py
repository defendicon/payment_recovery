"""Native Phase 9 synthetic sales lifecycle; private sockets-only QA guard.

The suite owns rollback after each case and never consumes a general queue or
enables production. New schema import is limited to three explicit app models.
"""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import frappe
from frappe.utils import today

from payment_recovery.enforcement import access, engine, exceptions
from payment_recovery.enforcement.exposure import current_exposure, lock_customer
from payment_recovery.tests.integration_forecasting import guard, setup_fixture


class SalesEnforcementIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = setup_fixture()
        from frappe.modules.import_file import import_file_by_path
        root = Path(__file__).resolve().parents[1] / 'payment_recovery' / 'doctype'
        previous = frappe.flags.in_fixtures
        previous_import = frappe.flags.in_import
        try:
            frappe.flags.in_fixtures = True
            for slug in ('recovery_sales_policy', 'recovery_sales_exception', 'recovery_sales_decision'):
                import_file_by_path(str(root / slug / (slug + '.json')), force=True)
        finally:
            frappe.flags.in_fixtures = previous
            frappe.flags.in_import = previous_import
        from payment_recovery.tests.metadata import import_metadata
        import_metadata('report/recovery_sales_decisions/recovery_sales_decisions.json')
        frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        frappe.db.rollback()
        frappe.destroy()

    def setUp(self):
        guard()
        frappe.set_user('Administrator')
        frappe.db.rollback()
        self.baseline = self.contents()
        self.customer = frappe.get_doc(dict(doctype='Customer',
            customer_name='Recovery Sales QA ' + frappe.generate_hash(length=12), customer_type='Company',
            customer_group='Recovery QA Customers', territory='All Territories')).insert().name
        code = 'QA-Sales-' + frappe.generate_hash(length=10)
        frappe.get_doc(dict(doctype='Item', item_code=code, item_name=code,
            item_group='All Item Groups', stock_uom='Nos', is_stock_item=0)).insert()
        self.item = code
        # Temporary isolated-site hooks exercise native Frappe run_method ordering
        # before the app publishes sales hooks. Existing application hooks remain.
        hooks = {key: dict(value) for key, value in frappe.get_doc_hooks().items()}
        for dt in engine.FIELDS:
            target = hooks.setdefault(dt, {})
            for event, handler in (('before_submit','before_sales'), ('on_submit','after_sales'),
                    ('before_update_after_submit','before_sales'), ('on_update_after_submit','after_sales')):
                target[event] = list(target.get(event, []))
                path = 'payment_recovery.enforcement.engine.' + handler
                if path not in target[event]:
                    target[event].append(path)
        self.hooks = patch.object(frappe.local, 'doc_events_hooks', hooks)
        self.hooks.start()

    def tearDown(self):
        self.hooks.stop()
        frappe.db.rollback()
        frappe.set_user('Administrator')
        self.assertEqual(self.contents(), self.baseline)

    def contents(self):
        data = {dt: frappe.db.sql(f'SELECT * FROM `tab{dt}` ORDER BY name', as_dict=True)
            for dt in ('Payment Entry', 'Journal Entry', 'Sales Invoice', 'Sales Order',
                       'GL Entry', 'Payment Ledger Entry', 'Sales Order Item',
                       'Sales Invoice Item', 'Delivery Note', 'Delivery Note Item')}
        data['settings'] = frappe.db.sql("SELECT * FROM tabSingles WHERE doctype='Payment Recovery Settings' ORDER BY field", as_dict=True)
        return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()

    def config(self, mode='Block', **flags):
        values = dict(doctype=access.POLICY, company=self.fixture['company'],
            sales_order_mode=mode, delivery_note_mode=mode, sales_invoice_mode=mode,
            check_credit_hold=0, check_approved_limit=0, require_approved_limit=0,
            check_overdue_invoices=0, check_broken_promises=0, check_risk=0,
            overdue_days=0, overdue_threshold=0, broken_threshold=0, risk_severity='High')
        values.update(flags)
        return frappe.get_doc(values).insert()

    def order(self, amount=100, submit=False):
        doc = frappe.get_doc(dict(doctype='Sales Order', company=self.fixture['company'], customer=self.customer,
            transaction_date=today(), delivery_date=today(), currency='PKR', conversion_rate=1,
            selling_price_list='Standard Selling', plc_conversion_rate=1,
            items=[dict(item_code=self.item, qty=1, rate=amount, delivery_date=today())])).insert()
        if submit:
            doc.submit()
        return doc

    def approval(self, amount):
        # Financial source fixture; approval workflows have their own native tests.
        frappe.get_doc(dict(doctype='Credit Limit Request', name=frappe.generate_hash(length=12),
            company=self.fixture['company'], customer=self.customer, currency='PKR',
            requested_limit=amount, request_status='Approved', decided_on=frappe.utils.now_datetime(),
            decided_by=self.fixture['manager'])).db_insert()

    def position(self):
        lock_customer(self.customer)
        return current_exposure(self.customer, self.fixture['company'])

    def test_absent_policy_and_default_off_do_not_change_native_sales(self):
        first = self.order(submit=True)
        config = self.config('OFF', require_approved_limit=1)
        self.order(submit=True)
        self.assertEqual(self.position()['total_credit_exposure'], 200)
        self.assertEqual(frappe.db.count(access.EVENT, {'customer':self.customer}), 0)
        self.assertEqual(config.sales_order_mode, 'OFF')
        first.cancel()
        self.assertEqual(self.position()['total_credit_exposure'], 100)

    def test_real_block_rolls_back_entire_native_sales_and_warning_persists_audit(self):
        config = self.config('Block', require_approved_limit=1)
        doc = self.order()
        before = self.contents()
        frappe.db.savepoint('blocked_sales')
        with self.assertRaisesRegex(frappe.ValidationError, 'NO_APPROVED_LIMIT'):
            doc.submit()
        frappe.db.rollback(save_point='blocked_sales')
        self.assertEqual(self.contents(), before)
        self.assertEqual(frappe.db.get_value('Sales Order', doc.name, 'docstatus'), 0)
        config.sales_order_mode = 'Warning'
        config.save()
        frappe.get_doc('Sales Order', doc.name).submit()
        event = frappe.get_last_doc(access.EVENT)
        self.assertEqual((event.outcome, event.reason_codes, event.exposure), ('WARN', 'NO_APPROVED_LIMIT', 100))
        before = self.contents()
        with self.assertRaises(frappe.PermissionError):
            event.db_set('outcome', 'ALLOW')
        with self.assertRaises(frappe.PermissionError):
            event.delete()
        self.assertEqual(self.contents(), before)

    def test_native_linked_delivery_and_invoice_replace_exposure_once(self):
        from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note
        from erpnext.stock.doctype.delivery_note.delivery_note import make_sales_invoice
        self.config('Block', check_approved_limit=1, require_approved_limit=1)
        self.approval(200)
        order = self.order(submit=True)
        self.assertEqual(self.position()['total_credit_exposure'], 100)
        delivery = make_delivery_note(order.name).insert()
        delivery.submit()
        self.assertEqual(self.position()['total_credit_exposure'], 100)
        standalone = frappe.copy_doc(delivery)
        for item in standalone.items:
            item.against_sales_order = item.so_detail = None
        standalone.insert()
        standalone.submit()
        self.assertEqual(self.position()['total_credit_exposure'], 200)
        invoice = make_sales_invoice(standalone.name).insert()
        invoice.submit()
        result = self.position()
        self.assertEqual((result['financial_outstanding'], result['sales_order_exposure'],
            result['delivery_exposure'], result['total_credit_exposure']), (100, 100, 0, 200))
        self.assertEqual(frappe.get_last_doc(access.EVENT).exposure, 200)

    def test_native_delivery_reopen_cannot_bypass_hold(self):
        from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note
        from frappe.utils import now_datetime
        self.config('Block', check_credit_hold=1)
        order = self.order(submit=True)
        delivery = make_delivery_note(order.name).insert().submit()
        delivery.update_status('Closed')
        frappe.get_doc(dict(doctype='Credit Hold Request', name=frappe.generate_hash(length=12),
            company=order.company, customer=self.customer, currency='PKR',
            requested_action='Hold', request_status='Approved', decided_on=now_datetime(),
            decided_by=self.fixture['manager'])).db_insert()
        before = self.contents()
        frappe.db.savepoint('delivery_reopen')
        with self.assertRaisesRegex(frappe.ValidationError, 'CREDIT_HOLD'):
            frappe.get_doc('Delivery Note', delivery.name).update_status('Submitted')
        frappe.db.rollback(save_point='delivery_reopen')
        self.assertEqual(frappe.db.get_value('Delivery Note', delivery.name, 'status'), 'Closed')
        self.assertEqual(self.contents(), before)

    def test_foreign_standalone_delivery_and_source_overflow_fail_closed(self):
        from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note
        from payment_recovery.enforcement import exposure
        self.config('Warning')
        order = self.order(submit=True)
        self.order(submit=True)
        doc = self.order()
        before = self.contents()
        frappe.db.savepoint('source_overflow')
        # Smaller fixture boundary exercises the real bounded SQL and native
        # submit path without claiming maximum-volume10,000-source performance.
        with patch.object(exposure, 'MAX_ROWS', 1):
            with self.assertRaisesRegex(frappe.ValidationError, 'source limit exceeded'):
                doc.submit()
        frappe.db.rollback(save_point='source_overflow')
        self.assertEqual(self.contents(), before)
        delivery = make_delivery_note(order.name)
        for item in delivery.items:
            item.against_sales_order = item.so_detail = None
        delivery.currency = 'USD'
        delivery.conversion_rate = 280
        delivery.insert()
        before = self.contents()
        frappe.db.savepoint('foreign_delivery')
        with self.assertRaisesRegex(frappe.ValidationError, 'Foreign currency standalone deliveries'):
            delivery.submit()
        frappe.db.rollback(save_point='foreign_delivery')
        self.assertEqual(self.contents(), before)

    def test_approved_limit_blocks_excess_and_native_credit_validation_is_preserved(self):
        self.config('Block', check_approved_limit=1)
        self.approval(100)
        self.order(submit=True)
        doc = self.order(1)
        before = self.contents()
        frappe.db.savepoint('limit_sales')
        with self.assertRaisesRegex(frappe.ValidationError, 'APPROVED_LIMIT_EXCEEDED'):
            doc.submit()
        frappe.db.rollback(save_point='limit_sales')
        self.assertEqual(before, self.contents())
        from erpnext.selling.doctype.sales_order.sales_order import SalesOrder
        with patch.object(SalesOrder, 'check_credit_limit', side_effect=frappe.ValidationError('native-credit-proof')):
            with self.assertRaisesRegex(frappe.ValidationError, 'native-credit-proof'):
                self.order(1, submit=True)

    def test_exception_is_maker_checker_bound_to_draft_and_consumed_transactionally(self):
        self.config('Block', require_approved_limit=1)
        doc = self.order()
        request = exceptions.request_exception('Sales Order', doc.name, 100, today(), 'Synthetic authorized exception')
        with self.assertRaises(frappe.ValidationError):
            exceptions.review_exception(request['exception'], 'Approved', 'Self approval denied')
        # Named recovery manager has current native source/company/customer scope.
        frappe.get_doc(dict(doctype='User Permission', user=self.fixture['manager'], allow='Customer',
            for_value=self.customer, apply_to_all_doctypes=1)).insert()
        frappe.set_user(self.fixture['manager'])
        exceptions.review_exception(request['exception'], 'Approved', 'Synthetic second actor approval')
        frappe.set_user('Administrator')
        doc.submit()
        self.assertEqual(frappe.db.get_value(access.EXCEPTION, request['exception'], 'status'), 'Used')
        event = frappe.get_last_doc(access.EVENT)
        self.assertEqual((event.outcome, event.exception), ('EXCEPTION', request['exception']))
        doc.cancel()
        self.assertEqual(self.position()['total_credit_exposure'], 0)

    def test_overdue_native_invoice_hold_broken_promise_and_risk_are_independent(self):
        from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
        from frappe.utils import add_days, now_datetime
        order = self.order(submit=True)
        invoice = make_sales_invoice(order.name).insert()
        invoice.submit()
        config = self.config('Block', check_overdue_invoices=1)
        with patch.object(engine, 'today', return_value=add_days(today(), 3)):
            facts, decision = engine.evaluate(order, engine.read_policy(order.company))
        self.assertEqual(facts['overdue_receivable'], 100)
        self.assertEqual(decision['reasons'], ['OVERDUE_RECEIVABLE'])
        config.check_overdue_invoices = 0
        config.check_credit_hold = 1
        config.save()
        frappe.get_doc(dict(doctype='Credit Hold Request', name=frappe.generate_hash(length=12),
            company=order.company, customer=self.customer, currency='PKR',
            requested_action='Hold', request_status='Approved', decided_on=now_datetime(),
            decided_by=self.fixture['manager'])).db_insert()
        self.assertEqual(engine.evaluate(order, engine.read_policy(order.company))[1]['reasons'], ['CREDIT_HOLD'])
        config.check_credit_hold = 0
        config.check_risk = 1
        config.save()
        frappe.get_doc(dict(doctype='Credit Risk Register', name=frappe.generate_hash(length=12),
            risk_key=frappe.generate_hash(length=16), company=order.company, customer=self.customer,
            currency='PKR', severity='High', risk_status='Open')).db_insert()
        self.assertEqual(engine.evaluate(order, engine.read_policy(order.company))[1]['reasons'], ['RISK_THRESHOLD'])
        config.check_risk = 0
        config.check_broken_promises = 1
        config.save()
        frappe.get_doc(dict(doctype='Customer Payment Commitment', name=frappe.generate_hash(length=12),
            company=order.company, customer=self.customer, commitment_currency='PKR',
            remaining_amount=25, promised_date=add_days(today(),-1), commitment_status='Broken Promise')).db_insert()
        self.assertEqual(engine.evaluate(order, engine.read_policy(order.company))[1]['reasons'], ['BROKEN_PROMISE'])
        # Reducing native return and cancellation paths stay available during hold.
        from erpnext.accounts.doctype.sales_invoice.sales_invoice import make_sales_return
        config.check_credit_hold = 1
        config.save()
        returned = make_sales_return(invoice.name).insert()
        returned.submit()
        self.assertEqual(returned.docstatus, 1)
        self.assertLessEqual(self.position()['total_credit_exposure'], 100)

    def test_exception_fingerprint_rejects_changed_draft_policy_amount_expiry_and_revoked_reviewer(self):
        config = self.config('Block', require_approved_limit=1)
        doc = self.order()
        request = exceptions.request_exception('Sales Order', doc.name, 100, today(), 'Synthetic bounded exception')
        name = request['exception']
        frappe.get_doc(dict(doctype='User Permission', user=self.fixture['manager'], allow='Customer',
            for_value=self.customer, apply_to_all_doctypes=1)).insert()
        frappe.set_user(self.fixture['manager'])
        exceptions.review_exception(name, 'Approved', 'Second actor approval')
        frappe.set_user('Administrator')
        self.assertIsNone(exceptions.approved_exception(doc, 101, engine.read_policy(doc.company)))
        changed = frappe.copy_doc(doc)
        changed.name = doc.name
        changed.base_grand_total = 101
        self.assertIsNone(exceptions.approved_exception(changed, 100, engine.read_policy(doc.company)))
        config.check_credit_hold = 1
        config.save()
        self.assertIsNone(exceptions.approved_exception(doc, 100, engine.read_policy(doc.company)))
        config.check_credit_hold = 0
        config.save()
        from frappe.utils import add_days
        frappe.db.set_value(access.EXCEPTION, name, 'valid_until', add_days(today(), -1))
        self.assertIsNone(exceptions.approved_exception(doc, 100, engine.read_policy(doc.company)))
        frappe.db.set_value(access.EXCEPTION, name, 'valid_until', today())
        original = access.company_allowed
        with patch.object(access, 'company_allowed', side_effect=lambda company,user=None,**kw:
                False if user == self.fixture['manager'] else original(company,user,**kw)):
            self.assertIsNone(exceptions.approved_exception(doc, 100, engine.read_policy(doc.company)))

    def test_native_status_reopen_cannot_bypass_hold_and_close_remains_available(self):
        from frappe.utils import now_datetime
        doc = self.order(submit=True)
        doc.update_status('Closed')
        self.assertEqual(self.position()['total_credit_exposure'], 0)

        self.config('Block', check_credit_hold=1)
        frappe.get_doc(dict(doctype='Credit Hold Request', name=frappe.generate_hash(length=12),
            company=doc.company, customer=self.customer, currency='PKR',
            requested_action='Hold', request_status='Approved', decided_on=now_datetime(),
            decided_by=self.fixture['manager'])).db_insert()
        frappe.db.savepoint('blocked_reopen')
        with self.assertRaisesRegex(frappe.ValidationError, 'CREDIT_HOLD'):
            frappe.get_doc('Sales Order', doc.name).update_status('Draft')
        frappe.db.rollback(save_point='blocked_reopen')
        self.assertEqual(frappe.db.get_value('Sales Order',doc.name,'status'),'Closed')
        self.assertEqual(self.position()['total_credit_exposure'], 0)

    def test_partial_native_billing_cancellation_and_amendment_preserve_exposure(self):
        from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
        self.config('Block', check_approved_limit=1, require_approved_limit=1)
        self.approval(100)
        order = self.order()
        order.items[0].qty = 5
        order.items[0].rate = 20
        order.save().submit()
        invoice = make_sales_invoice(order.name)
        invoice.items[0].qty = 2
        invoice.insert().submit()
        position = self.position()
        self.assertEqual((position['financial_outstanding'], position['sales_order_exposure'],
            position['total_credit_exposure']), (40, 60, 100))
        invoice.cancel()
        self.assertEqual(self.position()['total_credit_exposure'], 100)
        order.reload().cancel()
        self.assertEqual(self.position()['total_credit_exposure'], 0)
        amendment = frappe.copy_doc(order)
        amendment.amended_from = order.name
        amendment.docstatus = 0
        amendment.insert().submit()
        self.assertEqual(self.position()['total_credit_exposure'], 100)
        self.assertEqual(frappe.get_last_doc(access.EVENT).sales_document, amendment.name)

    def test_management_monitor_is_read_only_scoped_disabled_and_source_complete(self):
        from payment_recovery.enforcement.api import monitor_document
        from payment_recovery.customer360 import ledger
        doc = self.order()
        config = self.config('OFF', require_approved_limit=1)
        self.assertEqual(monitor_document(doc.doctype, doc.name),
            dict(status='DISABLED', company=doc.company))
        config.sales_order_mode = 'Block'
        config.save()
        self.order(submit=False)
        before = self.contents()
        count = frappe.db.count(access.EVENT, {'customer': self.customer})
        with patch.object(frappe.db, 'sql', wraps=frappe.db.sql) as queries:
            result = monitor_document(doc.doctype, doc.name)
        self.assertFalse(any('FOR UPDATE' in str(call.args[0]).upper()
            for call in queries.call_args_list))
        self.assertEqual(result['status'], 'CURRENT_STORED_POSITION')
        self.assertEqual(result['facts']['total_credit_exposure'], 0)
        self.assertEqual(result['decision']['reasons'], ['NO_APPROVED_LIMIT'])
        self.assertEqual(frappe.db.count(access.EVENT, {'customer': self.customer}), count)
        original = ledger.fields_readable
        with patch.object(ledger, 'fields_readable', side_effect=lambda dt, fields, **kw:
                False if dt == 'Sales Order' else original(dt, fields, **kw)):
            with self.assertRaises(frappe.PermissionError):
                monitor_document(doc.doctype, doc.name)
        self.assertEqual(self.contents(), before)
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):
            monitor_document(doc.doctype, doc.name)

    def test_native_update_items_cannot_increase_submitted_order_past_limit(self):
        from erpnext.controllers.accounts_controller import update_child_qty_rate
        self.config('Block', check_approved_limit=1)
        self.approval(100)
        doc = self.order(submit=True)
        before = self.contents()
        frappe.db.savepoint('update_sales_items')
        with self.assertRaisesRegex(frappe.ValidationError, 'APPROVED_LIMIT_EXCEEDED'):
            update_child_qty_rate('Sales Order', json.dumps([dict(
                docname=doc.items[0].name, item_code=self.item, qty=2, rate=100,
                conversion_factor=1, uom='Nos')]), doc.name)
        frappe.db.rollback(save_point='update_sales_items')
        self.assertEqual(self.contents(), before)
        self.assertEqual(self.position()['total_credit_exposure'], 100)

    def test_native_csv_import_parser_insert_and_submit_cannot_bypass_policy(self):
        import csv
        import tempfile
        from frappe.core.doctype.data_import.importer import Importer
        from payment_recovery.tests.integration_forecasting import ROOT
        self.config('Block', require_approved_limit=1)
        headers = ['company','customer','transaction_date','delivery_date','currency',
            'conversion_rate','selling_price_list','plc_conversion_rate',
            'items.item_code','items.qty','items.rate','items.delivery_date']
        values = [self.fixture['company'],self.customer,today(),today(),'PKR',1,
            'Standard Selling',1,self.item,1,100,today()]
        with tempfile.TemporaryDirectory(prefix='sales-import-', dir=ROOT) as directory:
            path = Path(directory) / 'synthetic-sales.csv'
            with path.open('w', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(headers)
                writer.writerow(values)
            specification = frappe.get_doc(dict(doctype='Data Import',
                reference_doctype='Sales Order',import_type='Insert New Records',
                submit_after_import=1,mute_emails=1))
            importer = Importer('Sales Order',data_import=specification,file_path=str(path),console=True)
            payloads = importer.import_file.get_payloads_for_import()
            self.assertEqual(len(payloads),1)
            self.assertEqual(payloads[0].doc['items'][0].item_code,self.item)
            # Exercise installed native parser plus actual row insert/submit.
            # Own rollback here rather than the batch loop's explicit commits.
            importer._uses_tree_aliases = False  # Sales Order is not a tree.
            before = self.contents()
            previous_import, previous_mute = frappe.flags.in_import, frappe.flags.mute_emails
            frappe.db.savepoint('native_import_sales')
            try:
                frappe.flags.in_import = True
                frappe.flags.mute_emails = True
                with self.assertRaisesRegex(frappe.ValidationError,'NO_APPROVED_LIMIT'):
                    importer.process_doc(payloads[0].doc)
                frappe.db.rollback(save_point='native_import_sales')
                self.assertEqual(self.contents(),before)
            finally:
                frappe.flags.in_import, frappe.flags.mute_emails = previous_import, previous_mute

    def test_native_workflow_submission_runs_enforcement_without_custom_schema(self):
        from frappe.model.workflow import apply_workflow
        self.assertFalse(frappe.db.exists('Workflow', dict(document_type='Sales Order', is_active=1)),
            'Do not replace another isolated fixture workflow')
        self.config('Block', require_approved_limit=1)
        doc = self.order()
        # Existing standard status avoids creating a Custom Field/DDL. All
        # workflow rows and metadata cache changes are isolated and rolled back.
        for state in ('Draft', 'To Deliver and Bill'):
            if not frappe.db.exists('Workflow State', state):
                frappe.get_doc(dict(doctype='Workflow State', workflow_state_name=state)).insert()
        action = 'QA Submit ' + frappe.generate_hash(length=8)
        frappe.get_doc(dict(doctype='Workflow Action Master', workflow_action_name=action)).insert()
        frappe.get_doc(dict(doctype='Workflow', workflow_name=action, document_type='Sales Order',
            is_active=1, workflow_state_field='status', send_email_alert=0,
            states=[dict(state='Draft', doc_status='0', allow_edit='Accounts User'),
                dict(state='To Deliver and Bill', doc_status='1', allow_edit='Accounts User')],
            transitions=[dict(state='Draft', action=action, next_state='To Deliver and Bill',
                allowed='Accounts User', allow_self_approval=1)])).insert()
        before = self.contents()
        frappe.db.savepoint('workflow_submit')
        try:
            with self.assertRaisesRegex(frappe.ValidationError, 'NO_APPROVED_LIMIT'):
                apply_workflow(doc.as_json(), action)
            frappe.db.rollback(save_point='workflow_submit')
            self.assertEqual(self.contents(), before)
            self.assertEqual(frappe.db.get_value('Sales Order', doc.name, 'docstatus'), 0)
        finally:
            frappe.db.rollback()
            frappe.clear_cache(doctype='Sales Order')

    def test_history_overflow_fails_closed_and_source_filter_remains_usable(self):
        from payment_recovery.enforcement.reporting import get_history
        self.config('Warning', require_approved_limit=1)
        doc = self.order(submit=True)
        event = frappe.get_last_doc(access.EVENT)
        for _ in range(2000):
            row = frappe.copy_doc(event)
            row.name = frappe.generate_hash(length=16)
            row.docstatus = 0
            row.idx = 0
            row.db_insert()
        with self.assertRaisesRegex(frappe.ValidationError, 'source limit exceeded'):
            get_history(dict(company=doc.company, customer=self.customer))
        with self.assertRaisesRegex(frappe.ValidationError, 'native list safety limit'):
            frappe.get_list(access.EVENT, pluck='name')
        result = get_history(dict(company=doc.company, customer=self.customer, outcome='BLOCK'))
        self.assertEqual((result['total_rows'], result['records']), (0, []))
        with self.assertRaises(frappe.ValidationError):
            get_history(dict(company=doc.company, page_size=101))

    def test_native_evidence_list_direct_export_legacy_share_and_customer_revocation(self):
        self.config('Warning',require_approved_limit=1)
        self.order(submit=True)
        event=frappe.get_last_doc(access.EVENT)
        user=self.fixture['manager']
        permission=frappe.get_doc(dict(doctype='User Permission',user=user,allow='Customer',
            for_value=self.customer,apply_to_all_doctypes=1)).insert()
        frappe.clear_cache(user=user)
        frappe.set_user(user)
        event.check_permission('read')
        self.assertIn(event.name,frappe.get_list(access.EVENT,pluck='name'))
        with self.assertRaises(frappe.PermissionError):
            event.check_permission('export')
        frappe.set_user('Administrator')
        # A pre-existing legacy share must fail closed, including native list.
        frappe.db.savepoint('legacy_share')
        share=frappe.get_doc(dict(doctype='DocShare',name=frappe.generate_hash(length=12),
            share_doctype=access.EVENT,share_name=event.name,user=user,read=1))
        share.db_insert()
        frappe.set_user(user)
        with self.assertRaises(frappe.PermissionError):
            event.check_permission('read')
        with self.assertRaises(frappe.PermissionError):
            frappe.get_list(access.EVENT,pluck='name')
        frappe.set_user('Administrator')
        # Roll back synthetic share only, then revoke the actual user permission.
        frappe.db.rollback(save_point='legacy_share')
        permission.delete()
        frappe.clear_cache(user=user)
        frappe.set_user(user)
        with self.assertRaises(frappe.PermissionError):
            event.check_permission('read')
        self.assertNotIn(event.name,frappe.get_list(access.EVENT,pluck='name'))

    def test_bounded_native_history_pagination_performance_unknown_limit_and_scope_revocation(self):
        import time
        from payment_recovery.enforcement.reporting import get_history
        self.config('Warning',require_approved_limit=1)
        self.order(submit=True)
        event=frappe.get_last_doc(access.EVENT)
        for _ in range(250):
            row=frappe.copy_doc(event)
            row.name=frappe.generate_hash(length=16)
            row.docstatus=0
            row.idx=0
            row.db_insert()
        before=self.contents()
        user=self.fixture['manager']
        permission=frappe.get_doc(dict(doctype='User Permission',user=user,allow='Customer',
            for_value=self.customer,apply_to_all_doctypes=1)).insert()
        frappe.clear_cache(user=user)
        frappe.set_user(user)
        started=time.monotonic()
        result=get_history(dict(company=self.fixture['company'],customer=self.customer,page=3,page_size=50))
        elapsed=time.monotonic()-started
        self.assertLess(elapsed,5)
        self.assertEqual((result['total_rows'],len(result['records'])),(251,50))
        self.assertTrue(all(row.approved_limit is None for row in result['records']))
        self.assertNotIn('total_amount',result)
        from payment_recovery.payment_recovery.report.recovery_sales_decisions.recovery_sales_decisions import execute
        columns,rows,message=execute(dict(company=self.fixture['company'],customer=self.customer))
        self.assertTrue(columns and rows and 'not additive' in message)
        with self.assertRaises(frappe.ValidationError):
            get_history(dict(company=self.fixture['company'],from_date='2000-01-01',to_date=today()))
        with self.assertRaises(frappe.ValidationError):
            get_history(dict(company=self.fixture['company'],outcome=['in',['ALLOW','WARN']]))
        frappe.set_user('Administrator')
        permission.delete()
        frappe.clear_cache(user=user)
        frappe.set_user(user)
        with self.assertRaises(frappe.PermissionError):
            get_history(dict(company=self.fixture['company'],customer=self.customer))
        frappe.set_user('Administrator')
        self.assertEqual(self.contents(),before)
        print('Sales history251/page50 complete authorization {:.3f}s'.format(elapsed),flush=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
