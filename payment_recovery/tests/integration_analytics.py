"""Phase 7 read-only analytics integration; private synthetic socket site only."""
import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import frappe
from payment_recovery.tests.integration_forecasting import guard, setup_fixture
from payment_recovery.tests import integration_forecasting as base
from payment_recovery.analytics import collections
from payment_recovery.analytics.metrics import money


class CollectionIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = setup_fixture()
        # A genuinely fresh namespace has not run the HTTP suite yet. Keep this
        # native permission fixture self-contained and limited to customer A.
        partial = 'recovery.qa.http.partial@example.invalid'
        if not frappe.db.exists('User', partial):
            frappe.get_doc(dict(doctype='User', email=partial,
                first_name='Synthetic Restricted Analyst', enabled=1,
                send_welcome_email=0, roles=[dict(role=role) for role in
                    ('Payment Recovery Administrator', 'Accounts User')])).insert()
        for allow, value in (('Company', cls.fixture['company']),
                             ('Customer', cls.fixture['customers'][0])):
            if not frappe.db.exists('User Permission', dict(user=partial, allow=allow, for_value=value)):
                frappe.get_doc(dict(doctype='User Permission', user=partial,
                    allow=allow, for_value=value, apply_to_all_doctypes=1)).insert()
        from frappe.modules.import_file import import_file_by_path
        root = Path(__file__).resolve().parents[1] / 'payment_recovery' / 'report'
        for report in ('recovery_collections', 'recovery_operations', 'recovery_portfolio', 'recovery_forecast_analytics'):
            import_file_by_path(str(root / report / (report + '.json')), force=True)
        frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        frappe.db.rollback()
        frappe.destroy()

    def setUp(self):
        guard()
        frappe.set_user('Administrator')
        frappe.db.savepoint('analytics_case')
        self.fixture = base.isolated_customer_fixture(type(self).fixture)
        self.filters = dict(from_date='2026-11-01', to_date='2026-11-30',
            as_of='2026-11-30', customer=self.fixture['customers'][0])

    def tearDown(self):
        frappe.db.rollback(save_point='analytics_case')
        frappe.set_user('Administrator')

    receipt = base.ForecastIntegration.receipt

    def checksum(self):
        guard()
        rows = {dt: frappe.db.sql(f'SELECT * FROM `tab{dt}` ORDER BY name', as_dict=True)
            for dt in ('Payment Entry', 'Journal Entry', 'Sales Invoice', 'Sales Order',
                       'GL Entry', 'Payment Ledger Entry')}
        return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()

    def test_receipts_boundaries_cancelled_grouping_pagination_and_no_accounting_writes(self):
        first = self.receipt('2026-11-01', 75)
        last = self.receipt('2026-11-30', 50)
        self.receipt('2026-10-31', 100)
        self.receipt('2026-12-01', 100)
        cancelled = self.receipt('2026-11-15', 100)
        cancelled.cancel()
        baseline = self.checksum()
        frappe.set_user(self.fixture['manager'])
        result = collections.run(self.filters)
        self.assertEqual(result['total_amount'], money(125))
        self.assertEqual(result['receipt_count'], 2)
        self.assertEqual({r['reference'] for r in result['records']}, {first.name, last.name})
        self.assertEqual({r['historical_officer'] for r in result['records']}, {'Unknown Historical Assignment'})
        grouped = collections.run({**self.filters, 'group_by': 'officer'})
        self.assertEqual(grouped['records'][0]['amount'], money(125))
        page = collections.run({**self.filters, 'page_size': 1, 'page': 2})
        self.assertEqual((len(page['records']), page['total_rows'], page['total_amount']), (1, 2, money(125)))
        self.assertEqual(self.checksum(), baseline)

    def test_confirmed_purpose_partition_and_residual_not_double_counted(self):
        from payment_recovery.commitments import instructions
        from frappe.utils import now_datetime
        receipt = self.receipt('2026-11-12', 100)
        instruction = frappe.get_doc(dict(doctype=instructions.DT, payment_entry=receipt.name,
            company=self.fixture['company'], customer=self.fixture['customers'][0],
            recovery_account=self.fixture['accounts'][0], purpose_code='GENERAL_RECOVERY',
            confirmed_amount=30, confirmation_reason='Synthetic report partition evidence',
            confirmed_by='Administrator', confirmed_on=now_datetime(), instruction_status='Active'))
        instructions.save_authorized(instruction)
        baseline = self.checksum()
        frappe.set_user(self.fixture['manager'])
        result = collections.run({**self.filters, 'group_by': 'purpose'})
        self.assertEqual({r['dimension']:r['amount'] for r in result['records']},
            {'GENERAL_RECOVERY': money(30), 'Unconfirmed Purpose': money(70)})
        self.assertEqual((result['total_amount'], result['receipt_count']), (money(100), 1))
        filtered = collections.run({**self.filters, 'purpose_code': 'GENERAL_RECOVERY'})
        self.assertEqual(filtered['total_amount'], money(30))
        self.assertEqual(self.checksum(), baseline)

    def test_foreign_company_guessed_customer_and_role_without_native_receipts_denied(self):
        self.receipt('2026-11-12', 100)
        frappe.set_user(self.fixture['manager'])
        for filters in ({**self.filters, 'company': 'Other Fictional Company'},
                        {**self.filters, 'customer': 'Missing Fictional Customer'}):
            with self.subTest(filters=filters), self.assertRaises(frappe.PermissionError):
                collections.run(filters)
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):
            collections.run(self.filters)
        frappe.set_user('Guest')
        with self.assertRaises(frappe.PermissionError):
            collections.run(self.filters)

    def test_partial_scope_cannot_recover_other_customer_via_grouping(self):
        self.receipt('2026-11-12', 100)
        partial = 'recovery.qa.http.partial@example.invalid'
        self.assertTrue(frappe.db.exists('User', partial), 'Run earlier-phase HTTP fixtures first')
        frappe.set_user(partial)
        result = collections.run({k:v for k,v in self.filters.items() if k != 'customer'})
        self.assertTrue(all(row['customer'] == self.fixture['customers'][0] for row in result['records']))
        with self.assertRaises(frappe.PermissionError):
            collections.run({**self.filters, 'customer': self.fixture['customers'][1]})

    def test_overflow_fails_without_partial_totals_and_bad_filters_are_rejected(self):
        self.receipt('2026-11-12', 100)
        frappe.set_user(self.fixture['manager'])
        # Exercise the real bounded DB path with a deliberately lower adapter cap.
        original = collections.bounded
        def low_cap(doctype, filters, fields, **kwargs):
            if doctype == collections.PAYMENT:
                kwargs['maximum'] = 0
            return original(doctype, filters, fields, **kwargs)
        with patch.object(collections, 'bounded', side_effect=low_cap):
            with self.assertRaisesRegex(frappe.ValidationError, 'source limit'):
                collections.run(self.filters)
        for values in ([], False, {'ignore_permissions': True}, {'group_by': 'sql'}):
            with self.subTest(values=values), self.assertRaises(frappe.ValidationError):
                collections.run(values)


    def test_commitment_current_balances_future_schedule_grouping_and_native_adapter(self):
        from payment_recovery.analytics import operations
        from payment_recovery.commitments.service import insert_authorized
        from payment_recovery.payment_recovery.report.recovery_operations.recovery_operations import execute
        from frappe.utils import today, add_days
        doc = frappe.get_doc(dict(doctype='Customer Payment Commitment',
            recovery_account=self.fixture['accounts'][0], company=self.fixture['company'],
            customer=self.fixture['customers'][0], commitment_date=today(),
            promised_date=add_days(today(), 7), promised_amount=200, remaining_amount=200,
            commitment_status='Upcoming', commitment_type='One-time',
            commitment_title='Synthetic report future promise', purpose_code='GENERAL_RECOVERY',
            commitment_currency='PKR'))
        insert_authorized(doc)
        filters = dict(customer=self.fixture['customers'][0], from_date=add_days(today(), 1),
            to_date=add_days(today(), 10), as_of=today())
        baseline = self.checksum()
        frappe.set_user(self.fixture['officer'])
        result = operations.run('commitments', filters)
        self.assertEqual(result['summary']['promised_amount'], money(200))
        self.assertEqual(result['records'][0]['due_state'], 'Upcoming')
        grouped = operations.run('commitments', {**filters, 'group_by':'purpose'})
        self.assertEqual(grouped['records'][0]['dimension'], 'GENERAL_RECOVERY')
        columns, rows, *_ = execute(dict(dataset='commitments', **filters))
        self.assertTrue(columns)
        self.assertEqual(rows[0]['reference'], doc.name)
        self.assertEqual(self.checksum(), baseline)
        frappe.set_user('Administrator')
        frappe.db.set_value(doc.doctype, doc.name, 'remaining_amount', 201)
        with self.assertRaisesRegex(frappe.ValidationError, 'balance requires review'):
            operations.run('commitments', filters)

    def test_real_communication_and_escalation_records_are_safe_and_current(self):
        from payment_recovery.analytics import operations
        from payment_recovery.tests import integration_communication as comm
        from payment_recovery.communication import escalation
        from frappe.utils import today
        helper = comm.CommunicationIntegration('runTest')
        helper.fixture = self.fixture
        helper.setUp()
        try:
            helper.approve()
            helper.contact()
            draft = helper.draft()
            helper.policy.enable_escalation = 1
            helper.policy.save()
            rule = helper.escalation_rule()
            opened = escalation.open_escalation(helper.account, rule.name, helper.account,
                'Synthetic analytics escalation')
            filters = dict(customer=helper.customer, from_date=today(), to_date=today())
            baseline = self.checksum()
            frappe.set_user(self.fixture['officer'])
            result = operations.run('communications', filters)
            self.assertEqual(result['records'][0]['reference'], draft['message'])
            self.assertEqual(result['summary']['record_count'], 1)
            self.assertEqual(result['summary']['acknowledged_messages'], 0)
            for private_field in ('rendered_body','masked_destination','contact_version','provider_reference'):
                self.assertNotIn(private_field, result['records'][0])
            result = operations.run('escalations', filters)
            self.assertEqual(result['records'][0]['reference'], opened['escalation'])
            self.assertFalse(result['records'][0]['sla_breached'])
            self.assertEqual(result['summary']['resolved_count'], 0)
            frappe.set_user(self.fixture['manager'])
            escalation.review_escalation(opened['escalation'], 'Resolve', 'Synthetic resolved report')
            result = operations.run('escalations', {**filters, 'group_by':'status'})
            self.assertEqual(result['records'][0]['dimension'], 'Resolved')
            self.assertEqual(result['summary']['resolved_count'], 1)
            self.assertEqual(self.checksum(), baseline)
        finally:
            helper.tearDown()


    def test_portfolio_native_aging_workload_pipeline_and_accounting_integrity(self):
        from payment_recovery.analytics import portfolio
        from payment_recovery.commitments.service import insert_authorized
        from frappe.utils import today, add_days
        customer = self.fixture['customers'][0]
        company = self.fixture['company']
        cash = frappe.db.get_value('Account', dict(company=company, account_type='Cash', is_group=0), 'name')
        center = frappe.db.get_value('Company', company, 'cost_center')
        journal = frappe.get_doc(dict(doctype='Journal Entry', company=company,
            posting_date=today(), voucher_type='Journal Entry',
            user_remark='Synthetic analytics native portfolio fixture', accounts=[
                dict(account=self.fixture['receivable_account'], party_type='Customer',
                    party=customer, debit_in_account_currency=1000, cost_center=center),
                dict(account=cash, credit_in_account_currency=1000, cost_center=center)]))
        journal.insert()
        journal.submit()
        self.receipt(today(), 75)
        account = self.fixture['accounts'][0]
        frappe.db.set_value('Customer Recovery Account', account, 'next_followup_date', add_days(today(), -1))
        promise = frappe.get_doc(dict(doctype='Customer Payment Commitment', recovery_account=account,
            company=company, customer=customer, commitment_date=today(),
            promised_date=add_days(today(), -1), promised_amount=200, remaining_amount=200,
            commitment_status='Broken Promise', commitment_type='One-time',
            commitment_title='Synthetic native portfolio pipeline', purpose_code='GENERAL_RECOVERY',
            commitment_currency='PKR'))
        insert_authorized(promise)
        baseline = self.checksum()
        from payment_recovery.analytics import operations
        position = operations.run('credit_positions', dict(customer=customer))['records'][0]
        self.assertEqual(position['financial_outstanding'], money(925))
        self.assertEqual(position['total_credit_exposure'], money(925))
        frappe.set_user(self.fixture['manager'])
        result = portfolio.run(dict(customer=customer))
        self.assertEqual(result['summary']['net_outstanding'], money(925))
        self.assertEqual(result['summary']['gross_receivable'], money(1000))
        self.assertEqual(result['summary']['unallocated_credit'], money(75))
        self.assertEqual(result['summary']['overdue_followups'], 1)
        self.assertEqual(result['summary']['promise_remaining'], money(200))
        self.assertEqual(result['summary']['overdue_promise_remaining'], money(200))
        grouped = portfolio.run(dict(customer=customer, group_by='officer'))
        self.assertEqual(grouped['summary'], result['summary'])
        self.assertEqual(grouped['records'][0]['net_outstanding'], money(925))
        page = portfolio.run(dict(customer=customer, page=2))
        self.assertEqual(page['records'], [])
        self.assertEqual(page['summary'], result['summary'])
        prior = portfolio.run(dict(customer=customer, as_of=add_days(today(), -2)))
        self.assertEqual(prior['summary']['net_outstanding'], money(0))
        self.assertEqual(prior['summary']['promise_remaining'], money(200))
        self.assertEqual(self.checksum(), baseline)
        with self.assertRaises(frappe.PermissionError):
            portfolio.run(dict(company='Other Fictional Company'))
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):
            portfolio.run(dict(customer=customer))

    def test_current_credit_order_and_linked_delivery_are_not_double_counted(self):
        from payment_recovery.analytics import operations
        from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note
        from frappe.utils import today
        code = 'QA-Analytics-' + frappe.generate_hash(length=10)
        frappe.get_doc(dict(doctype='Item', item_code=code, item_name=code,
            item_group='All Item Groups', stock_uom='Nos', is_stock_item=0)).insert()
        company, customer = self.fixture['company'], self.fixture['customers'][0]
        order = frappe.get_doc(dict(doctype='Sales Order', company=company, customer=customer,
            transaction_date=today(), delivery_date=today(), currency='PKR', conversion_rate=1,
            selling_price_list='Standard Selling', plc_conversion_rate=1,
            items=[dict(item_code=code, qty=1, rate=100, delivery_date=today())]))
        order.insert()
        order.submit()
        baseline = self.checksum()
        row = operations.run('credit_positions', dict(customer=customer))['records'][0]
        self.assertEqual((row['sales_order_exposure'], row['delivery_exposure'], row['total_credit_exposure']),
            (money(100), money(0), money(100)))
        self.assertIsNone(row['effective_approved_limit'])
        self.assertIsNone(row['utilization_percent'])
        self.assertEqual(self.checksum(), baseline)
        delivery = make_delivery_note(order.name)
        delivery.insert()
        delivery.submit()
        baseline = self.checksum()
        row = operations.run('credit_positions', dict(customer=customer))['records'][0]
        self.assertEqual((row['sales_order_exposure'], row['delivery_exposure'], row['total_credit_exposure']),
            (money(100), money(0), money(100)))
        self.assertEqual(self.checksum(), baseline)
        # An independent delivery adds exposure; its invoice replaces that exposure
        # with receivable rather than contributing a second delivery amount.
        standalone = frappe.copy_doc(delivery)
        for item in standalone.items:
            item.against_sales_order = None
            item.so_detail = None
        standalone.insert()
        standalone.submit()
        baseline = self.checksum()
        row = operations.run('credit_positions', dict(customer=customer))['records'][0]
        self.assertEqual((row['sales_order_exposure'], row['delivery_exposure'], row['total_credit_exposure']),
            (money(100), money(100), money(200)))
        self.assertEqual(self.checksum(), baseline)
        from erpnext.stock.doctype.delivery_note.delivery_note import make_sales_invoice
        invoice = make_sales_invoice(standalone.name)
        invoice.insert()
        invoice.submit()
        baseline = self.checksum()
        row = operations.run('credit_positions', dict(customer=customer))['records'][0]
        self.assertEqual((row['financial_outstanding'], row['sales_order_exposure'],
            row['delivery_exposure'], row['total_credit_exposure']),
            (money(100), money(100), money(0), money(200)))
        self.assertEqual(self.checksum(), baseline)
        original = frappe.has_permission
        def deny_invoice(doctype, *args, **kwargs):
            return False if doctype == 'Sales Invoice' else original(doctype, *args, **kwargs)
        with patch.object(frappe, 'has_permission', side_effect=deny_invoice):
            with self.assertRaises(frappe.PermissionError):
                operations.run('credit_positions', dict(customer=customer))
        def deny_order(doctype, *args, **kwargs):
            return False if doctype == 'Sales Order' else original(doctype, *args, **kwargs)
        with patch.object(frappe, 'has_permission', side_effect=deny_order):
            with self.assertRaises(frappe.PermissionError):
                operations.run('credit_positions', dict(customer=customer))
        from payment_recovery.analytics import credit
        with patch.object(credit.ledger, 'fields_readable', return_value=False):
            with self.assertRaises(frappe.PermissionError):
                operations.run('credit_positions', dict(customer=customer))

    def test_credit_decision_history_temporary_expiry_and_private_notes(self):
        from payment_recovery.analytics import operations
        from payment_recovery.credit import approval, hold, temporary
        from frappe.utils import today, add_days
        customer = self.fixture['customers'][0]
        frappe.set_user(self.fixture['manager'])
        requested = approval.create_credit_request(customer, 1000, 30, 'Private synthetic credit request')
        frappe.set_user('Administrator')
        approval.decide_credit_request(requested['request'], 'Approved', 'Private synthetic approval')
        frappe.set_user(self.fixture['manager'])
        facility = temporary.create_temporary_request(customer, 200, today(), add_days(today(), 2),
            'Private synthetic temporary request')
        held = hold.create_hold_request(customer, 'Hold', 'Management Decision',
            'Private synthetic hold request', today())
        frappe.set_user('Administrator')
        temporary.decide_temporary_request(facility['request'], 'Approved', 'Private synthetic facility decision')
        hold.decide_hold_request(held['request'], 'Approved', 'Private synthetic hold decision')
        self.receipt(today(), 75)
        baseline = self.checksum()
        frappe.set_user(self.fixture['manager'])
        filters = dict(customer=customer, from_date=today(), to_date=today())
        for dataset, reference in [('credit_approvals', requested['request']),
                                   ('temporary_credit', facility['request']), ('credit_holds', held['request'])]:
            result = operations.run(dataset, filters)
            self.assertEqual(result['summary']['record_count'], 1)
            row = result['records'][0]
            self.assertEqual((row['reference'], row['status']), (reference, 'Approved'))
            for private in ('request_reason', 'decision_reason', 'customer_name'):
                self.assertNotIn(private, row)
            self.assertNotIn('effective_limit', result['summary'])
            if dataset == 'temporary_credit':
                self.assertEqual(row['validity_at_as_of'], 'Within Approved Window')
                self.assertEqual(row['additional_limit'], money(200))
        # Current positions use full policy history, independent of request window.
        frappe.set_user('Administrator')
        result = operations.run('credit_positions', dict(customer=customer, from_date='2026-11-01'))
        row = result['records'][0]
        self.assertEqual((row['permanent_approved_limit'], row['temporary_additional_limit'],
            row['effective_approved_limit']), (money(1000), money(200), money(1200)))
        self.assertEqual((row['status'], row['credit_hold'], row['available_credit']),
            ('On Hold', True, money(0)))
        self.assertTrue(row['hold_review_due'])
        self.assertEqual(row['temporary_expiry'], frappe.utils.getdate(add_days(today(), 2)))
        self.assertEqual(row['total_credit_exposure'], row['financial_outstanding'] +
            row['sales_order_exposure'] + row['delivery_exposure'])
        self.assertEqual(row['financial_outstanding'], money(-75))
        self.assertNotIn('request_reason', json.dumps(row, default=str))
        self.assertEqual(result['summary']['held_customers'], 1)
        with self.assertRaisesRegex(frappe.ValidationError, 'today'):
            operations.run('credit_positions', dict(customer=customer, as_of='2026-11-30'))
        grouped = operations.run('credit_positions', dict(customer=customer, group_by='customer'))
        self.assertEqual(grouped['records'][0]['effective_approved_limit'], money(1200))
        # Native permissions must remain effective even for an otherwise allowed account.
        original = frappe.has_permission
        def deny_holds(doctype, *args, **kwargs):
            return False if doctype == 'Credit Hold Request' else original(doctype, *args, **kwargs)
        with patch.object(frappe, 'has_permission', side_effect=deny_holds):
            with self.assertRaises(frappe.PermissionError):
                operations.run('credit_positions', dict(customer=customer))
        # A hidden source row must fail closed rather than understate exposure.
        original_bounded = collections.bounded
        def hide_approved(doctype, *args, **kwargs):
            if doctype == 'Temporary Credit Request' and not kwargs.get('trusted'):
                return []
            return original_bounded(doctype, *args, **kwargs)
        with patch.object(collections, 'bounded', side_effect=hide_approved):
            with self.assertRaises(frappe.PermissionError):
                operations.run('credit_positions', dict(customer=customer))
        frappe.set_user(self.fixture['manager'])
        released = hold.create_hold_request(customer, 'Release', 'Payment Received',
            'Synthetic reporting release', None)
        frappe.set_user('Administrator')
        hold.decide_hold_request(released['request'], 'Approved', 'Synthetic reporting release decision')
        released_row = operations.run('credit_positions', dict(customer=customer))['records'][0]
        self.assertFalse(released_row['credit_hold'])
        self.assertEqual(released_row['available_credit'], money(1275))
        from payment_recovery.analytics import credit
        future = add_days(today(), 3)
        with patch.object(credit, 'today', return_value=future), patch.object(operations, 'today', return_value=future):
            expired_row = operations.run('credit_positions', dict(customer=customer))['records'][0]
        self.assertEqual(expired_row['effective_approved_limit'], money(1000))
        self.assertIsNone(expired_row['temporary_expiry'])
        self.assertEqual(self.checksum(), baseline)

    def test_allocation_reversal_history_is_not_additional_cash(self):
        from payment_recovery.analytics import operations
        from payment_recovery.commitments import service, allocation
        from frappe.utils import today
        from uuid import uuid4
        settings = frappe.get_single('Payment Recovery Settings')
        settings.update(dict(enable_advanced_commitments=1, enable_multiple_commitments=1,
            enable_purpose_matching=1, enable_payment_matching=0))
        settings.save()
        promise = frappe.get_doc(dict(doctype='Customer Payment Commitment',
            recovery_account=self.fixture['accounts'][0], company=self.fixture['company'],
            customer=self.fixture['customers'][0], commitment_date=today(), promised_date=today(),
            promised_amount=200, remaining_amount=200, commitment_status='Due Today',
            commitment_type='One-time', commitment_title='Synthetic report allocation',
            purpose_code='GENERAL_RECOVERY', commitment_currency='PKR'))
        service.insert_authorized(promise)
        receipt = self.receipt(today(), 75)
        allocation.allocate_payment(receipt.name, [dict(commitment=promise.name, amount=75)],
            'Synthetic report allocation', uuid4().hex)
        filters = dict(customer=self.fixture['customers'][0], from_date=today(), to_date=today())
        baseline = self.checksum()
        frappe.set_user(self.fixture['manager'])
        result = operations.run('allocations', filters)
        self.assertEqual(result['summary']['active_applied_amount'], money(75))
        self.assertEqual(result['summary']['reversed_amount'], money(0))
        self.assertEqual(collections.run(filters)['total_amount'], money(75))
        allocation.reverse_allocation(result['records'][0]['reference'], 'Synthetic report reversal')
        result = operations.run('allocations', filters)
        self.assertEqual(result['summary']['active_applied_amount'], money(0))
        self.assertEqual(result['summary']['reversed_amount'], money(75))
        self.assertEqual(collections.run(filters)['total_amount'], money(75))
        self.assertEqual(self.checksum(), baseline)

    def test_recurring_agreement_performance_reuses_schedule_integrity(self):
        from payment_recovery.analytics import operations
        from payment_recovery.tests import integration_communication as comm
        from payment_recovery.commitments import agreements, generation
        from frappe.utils import today
        helper = comm.CommunicationIntegration('runTest')
        helper.fixture = self.fixture
        helper.setUp()
        try:
            settings = frappe.get_single('Payment Recovery Settings')
            settings.update(dict(enable_advanced_commitments=1, enable_multiple_commitments=1,
                enable_recurring_commitments=1, enable_installment_generation=1))
            settings.save()
            configuration = dict(agreement_title='Synthetic analytics recurring performance',
                agreement_model='Fixed Outstanding', installment_amount=100, agreement_amount=100,
                start_date=today(), end_date=today(), frequency='Daily', interval=1,
                purpose_code='GENERAL_RECOVERY')
            preview = agreements.preview_agreement(helper.account, configuration)
            created = agreements.create_agreement(helper.account, configuration, preview['schedule_fingerprint'])
            frappe.set_user('Administrator')
            for action in ('Approve', 'Activate'):
                agreements.transition_agreement(created['agreement'], action, preview['schedule_fingerprint'],
                    'Synthetic independent analytics review')
            frappe.set_user(self.fixture['manager'])
            filters = dict(customer=helper.customer, from_date=today(), to_date=today())
            before = operations.run('agreements', filters)
            self.assertEqual(before['summary']['not_generated_amount'], money(100))
            generated = generation.generate_installments(created['agreement'])
            self.assertEqual(generated['created_count'], 1)
            baseline = self.checksum()
            result = operations.run('agreements', filters)
            self.assertEqual(result['summary']['expected_total'], money(100))
            self.assertEqual(result['summary']['generated_principal'], money(100))
            self.assertEqual(result['summary']['generated_unpaid'], money(100))
            self.assertEqual(result['summary']['received_amount'], money(0))
            self.assertEqual(result['summary']['not_generated_amount'], money(0))
            self.assertEqual(self.checksum(), baseline)
            from payment_recovery.commitments import instructions
            settings.update(dict(enable_payment_instructions=1, enable_purpose_matching=1,
                enable_advance_allocation=1, enable_split_allocation=1))
            settings.save()
            with patch.object(self, 'fixture', {**self.fixture, 'customers':[helper.customer]}):
                receipt = self.receipt(today(), 75)
            confirmed = instructions.confirm_payment(receipt.name, 'GENERAL_RECOVERY', 75,
                'Synthetic report advance evidence', recurring_agreement=created['agreement'])
            baseline = self.checksum()
            advances = operations.run('advances', dict(customer=helper.customer))
            self.assertEqual(advances['summary']['confirmed_amount'], money(75))
            self.assertEqual(advances['summary']['available_amount'], money(75))
            self.assertNotIn('confirmation_reason', advances['records'][0])
            instructions.revoke_instruction(confirmed['instruction'], 'Synthetic advance revocation')
            advances = operations.run('advances', dict(customer=helper.customer))
            self.assertEqual(advances['summary']['available_amount'], money(0))
            self.assertEqual(self.checksum(), baseline)
            frappe.set_user('Administrator')
            frappe.db.set_value('Recurring Payment Agreement', created['agreement'], 'schedule_fingerprint', 'invalid')
            with self.assertRaisesRegex(frappe.ValidationError, 'integrity mismatch'):
                operations.run('agreements', filters)
        finally:
            helper.tearDown()

    def test_target_proration_and_snapshot_observations_never_sum_overlapping_cash(self):
        from payment_recovery.analytics import forecast
        from payment_recovery.forecasting import snapshots
        target = frappe.get_doc(dict(doctype='Recovery Target', company=self.fixture['company'],
            currency='PKR', target_scope='Customer', customer=self.fixture['customers'][0],
            from_date='2026-11-01', to_date='2026-11-30', target_amount=300, target_status='Active')).insert()
        self.receipt('2026-11-03', 50)
        filters = dict(from_date='2026-11-01', to_date='2026-11-15', as_of='2026-11-30',
            customer=self.fixture['customers'][0])
        baseline = self.checksum()
        frappe.set_user(self.fixture['manager'])
        targets = forecast.run('targets', filters)
        row = next(r for r in targets['records'] if r['reference'] == target.name)
        self.assertEqual(row['period_target'], money(150))
        self.assertEqual(row['target_to_date'], money(150))
        self.assertEqual(row['actual_receipts'], money(50))
        self.assertEqual(row['shortfall_to_date'], money(100))
        self.assertNotIn('actual_receipts', targets['summary'])
        with patch.object(snapshots, 'today', return_value='2026-11-02'), patch('payment_recovery.forecasting.engine.today', return_value='2026-11-02'):
            created = snapshots.create_snapshot(frappe.get_single('Payment Recovery Settings'), days=3)
        result = forecast.run('forecast_accuracy', dict(from_date='2026-11-02', to_date='2026-11-02', as_of='2026-11-30'))
        row = next(r for r in result['records'] if r['reference'] == created['snapshot'])
        self.assertEqual(row['actual'], money(50))
        self.assertTrue(row['period_completed'])
        self.assertEqual(row['forecast_error'], row['actual']-row['projected'])
        self.assertNotIn('snapshot_payload', row)
        self.assertNotIn('actual', result['summary'])
        self.assertEqual(self.checksum(), baseline)
        with self.assertRaises(frappe.ValidationError):
            forecast.run('forecast_accuracy', self.filters)
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):
            forecast.run('targets', filters)

    def test_customer_read_scope_rechecks_native_bindings_and_restores_broader_scope(self):
        from payment_recovery.configuration.scope import authorized_company
        from payment_recovery.security.read_scope import customer_read_scope, scoped_read
        from payment_recovery.security.document_access import allowed_accounts, account_read_binding
        frappe.set_user(self.fixture['manager'])
        first, second = self.fixture['accounts']
        @scoped_read
        def read():
            with authorized_company(self.fixture['company']):
                self.assertIn(second, allowed_accounts())
                self.assertIsNotNone(account_read_binding(second, frappe.session.user))
                with customer_read_scope(self.fixture['customers'][0]):
                    self.assertEqual(allowed_accounts(), [first])
                    self.assertIsNotNone(account_read_binding(first, frappe.session.user))
                    self.assertIsNone(account_read_binding(second, frappe.session.user))
                    frappe.get_doc('Customer Recovery Account', first).check_permission('read')
                    with self.assertRaises(frappe.PermissionError):
                        frappe.get_doc('Customer Recovery Account', second).check_permission('read')
                self.assertIn(second, allowed_accounts())
                frappe.get_doc('Customer Recovery Account', second).check_permission('read')
        baseline = self.checksum()
        read()
        self.assertEqual(self.checksum(), baseline)

    def test_populated_source_query_budget_full_totals_and_revocation(self):
        import time
        from payment_recovery.analytics import operations
        from payment_recovery.commitments.service import insert_authorized
        from frappe.utils import today
        for index in range(250):
            insert_authorized(frappe.get_doc(dict(doctype='Customer Payment Commitment',
                recovery_account=self.fixture['accounts'][0], company=self.fixture['company'],
                customer=self.fixture['customers'][0], commitment_date=today(), promised_date=today(),
                promised_amount=2, remaining_amount=2, commitment_status='Due Today',
                commitment_type='One-time', commitment_title='Synthetic analytics volume '+str(index),
                purpose_code='GENERAL_RECOVERY', commitment_currency='PKR')))
        baseline = self.checksum()
        frappe.set_user(self.fixture['manager'])
        filters = dict(customer=self.fixture['customers'][0], from_date=today(), to_date=today(), page_size=50, page=3)
        statements = []
        original = frappe.db.sql
        def counted(*args, **kwargs):
            statements.append(1)
            return original(*args, **kwargs)
        start = time.monotonic()
        with patch.object(frappe.db, 'sql', side_effect=counted):
            result = operations.run('commitments', filters)
        elapsed = time.monotonic()-start
        self.assertEqual(result['total_rows'], 250)
        self.assertEqual(len(result['records']), 50)
        self.assertEqual(result['summary']['remaining_amount'], money(500))
        print(f'Analytics source budget: rows=250 queries={len(statements)} seconds={elapsed:.3f}')
        self.assertLess(len(statements), 1000, 'Scoped source query budget exceeded')
        self.assertLess(elapsed, 5, 'Scoped source execution budget exceeded')
        self.assertEqual(self.checksum(), baseline)
        # A new report run must also observe assignment revocation immediately.
        frappe.set_user(self.fixture['officer'])
        self.assertEqual(operations.run('commitments', filters)['total_rows'], 250)
        frappe.set_user('Administrator')
        frappe.db.set_value('Customer Recovery Account', self.fixture['accounts'][0],
            'assigned_user', self.fixture['manager'])
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):
            operations.run('commitments', filters)
        # Every execution must observe current user enablement; no report cache.
        frappe.set_user('Administrator')
        frappe.db.set_value('User', self.fixture['manager'], 'enabled', 0)
        frappe.set_user(self.fixture['manager'])
        with self.assertRaises(frappe.PermissionError):
            operations.run('commitments', filters)

    def test_native_report_execution_export_gate_and_empty_page(self):
        from frappe.desk import query_report
        self.receipt('2026-11-12', 100)
        frappe.set_user(self.fixture['manager'])
        result = query_report.run('Recovery Collections', filters=self.filters,
            ignore_prepared_report=True, are_default_filters=False)
        self.assertEqual(len(result['result']), 1)
        self.assertEqual(money(result['result'][0]['amount']), money(100))
        self.assertEqual(result['report_summary'][0]['value'], money(100))
        original = frappe.local.form_dict
        try:
            frappe.local.form_dict = frappe._dict(report_name='Recovery Collections',
                file_format_type='CSV', filters=json.dumps(self.filters), export_in_background=0)
            with self.assertRaises(frappe.PermissionError):
                query_report.export_query()
            frappe.set_user('Administrator')
            frappe.local.form_dict = frappe._dict(report_name='Recovery Collections',
                file_format_type='CSV', filters=json.dumps(self.filters), export_in_background=0)
            query_report.export_query()
            self.assertTrue(frappe.response.get('filecontent'))
            self.assertIn(b'100', frappe.response['filecontent'])
        finally:
            frappe.local.form_dict = original
            frappe.local.response.pop('filecontent', None)
        frappe.set_user(self.fixture['manager'])
        result = query_report.run('Recovery Collections', filters={**self.filters, 'page':2},
            ignore_prepared_report=True, are_default_filters=False)
        self.assertEqual(result['result'], [])
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):
            query_report.run('Recovery Collections', filters=self.filters,
                ignore_prepared_report=True, are_default_filters=False)

    def test_risk_conditions_not_additive_and_financial_review_privacy(self):
        from payment_recovery.analytics import operations
        from payment_recovery.credit import register
        from payment_recovery.commitments import review
        from frappe.utils import today, now_datetime
        customer = self.fixture['customers'][0]
        for code in ('SYNTHETIC_ANALYTICS_A', 'SYNTHETIC_ANALYTICS_B'):
            key = register.make_risk_key(self.fixture['company'], customer, code)
            register.apply_action(dict(action='CREATE', values=dict(risk_key=key,
                company=self.fixture['company'], customer=customer, risk_code=code,
                severity='High', currency='PKR', credit_exposure=100, effective_approved_limit=200,
                has_approved_limit=1, risk_amount=100, risk_amount_available=1,
                assigned_user=self.fixture['officer'], risk_message='Private synthetic note')), now_datetime())
        account = frappe.get_doc('Customer Recovery Account', self.fixture['accounts'][0])
        name = review.record(account, 'synthetic_report', account.name, 'Private synthetic review note')
        filters = dict(customer=customer, from_date=today(), to_date=today())
        baseline = self.checksum()
        frappe.set_user(self.fixture['manager'])
        risk = operations.run('credit_risk', filters)
        self.assertEqual(risk['summary']['affected_customers'], 1)
        self.assertEqual(risk['summary']['record_count'], 2)
        self.assertNotIn('credit_exposure', risk['summary'])
        self.assertTrue(all(row['utilization_percent'] == money(50) for row in risk['records']))
        result = operations.run('financial_reviews', filters)
        self.assertIn(name, [row['reference'] for row in result['records']])
        self.assertNotIn('review_message', result['records'][0])
        self.assertEqual(self.checksum(), baseline)


if __name__ == '__main__':
    unittest.main(verbosity=2)
