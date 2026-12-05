"""Independent native financial allocation races; private socket QA only.

Retains fictional receipts/promises and immutable allocation evidence. Each worker
owns bounded full-transaction conflict retries; no service commits are introduced.
"""
import hashlib
import json
import multiprocessing
from queue import Empty
import unittest
from uuid import uuid4

from payment_recovery.tests.concurrency_forecasting import connect_qa


def allocate(values, barrier, results):
    f = connect_qa()
    try:
        from payment_recovery.commitments.allocation import allocate_payment
        f.set_user('recovery.qa.manager@example.invalid')
        f.db.sql('SELECT name FROM `tabRecovery Payment Allocation` LIMIT 1')
        barrier.wait(timeout=30)
        for attempt in range(4):
            try:
                if values.get('instruction'):
                    from payment_recovery.commitments.instructions import apply_instruction
                    result = apply_instruction(values['instruction'], company=values['company'])
                elif values.get('agreement'):
                    from payment_recovery.commitments.generation import generate_installments
                    result = generate_installments(values['agreement'], company=values['company'])
                    result['status'] = 'GENERATED' if result['created_count'] else 'ALREADY_GENERATED'
                else:
                    result = allocate_payment(values['payment'],
                        [dict(commitment=values['promise'], amount=100)],
                        'Synthetic independent financial allocation race', uuid4().hex,
                        company=values['company'])
                f.db.commit()
                results.put(dict(status=result['status'], conflicts=attempt))
                return
            except (f.QueryDeadlockError, f.QueryTimeoutError):
                f.db.rollback()
                if attempt == 3:
                    raise
            except f.ValidationError as exc:
                f.db.rollback()
                results.put(dict(status='REJECTED', reason=str(exc), conflicts=attempt))
                return
    except Exception as exc:
        f.db.rollback()
        results.put(dict(status='ERROR', error_type=type(exc).__name__))
    finally:
        f.destroy()


class CommitmentConcurrency(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from payment_recovery.tests.integration_forecasting import setup_fixture
        cls.fixture = setup_fixture()
        cls.f = __import__('frappe')
        cls.f.destroy()

    def setUp(self):
        self.f = f = connect_qa()
        self.settings = f.get_single('Payment Recovery Settings')
        fields = ('enable_advanced_commitments', 'enable_multiple_commitments',
                  'enable_purpose_matching', 'enable_payment_matching',
                  'enable_payment_instructions', 'enable_advance_allocation',
                  'enable_recurring_commitments', 'enable_installment_generation')
        self.flags = {key: self.settings.get(key) for key in fields}
        self.settings.update(dict(enable_advanced_commitments=1, enable_multiple_commitments=1,
                                  enable_purpose_matching=1, enable_payment_matching=0))
        self.settings.save()
        from payment_recovery.tests.integration_forecasting import isolated_customer_fixture
        self.fixture = isolated_customer_fixture(type(self).fixture)
        f.db.commit()

    def tearDown(self):
        f = self.f
        try:
            f.db.rollback()
            f.set_user('Administrator')
            settings = f.get_single('Payment Recovery Settings')
            settings.update(self.flags)
            settings.save()
            f.db.commit()
        finally:
            f.destroy()

    def contents(self):
        f = self.f
        rows = {dt: f.db.sql(f'SELECT * FROM `tab{dt}` ORDER BY name', as_dict=True)
                for dt in ('Payment Entry', 'Payment Entry Reference', 'Journal Entry',
                           'Journal Entry Account', 'Sales Invoice', 'Sales Invoice Item',
                           'Sales Order', 'Sales Order Item', 'Delivery Note',
                           'Delivery Note Item', 'GL Entry', 'Payment Ledger Entry')}
        rows['settings'] = f.db.sql('SELECT * FROM `tabSingles` ORDER BY doctype, field', as_dict=True)
        return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()

    def fixtures(self, amounts, future_days=0):
        from frappe.utils import today, add_days
        from payment_recovery.commitments import service
        from payment_recovery.tests import integration_forecasting as base
        f = self.f
        company, customer = self.fixture['company'], self.fixture['customers'][0]
        cash = f.db.get_value('Account', dict(company=company, account_type='Cash', is_group=0), 'name')
        center = f.db.get_value('Company', company, 'cost_center')
        journal = f.get_doc(dict(doctype='Journal Entry', company=company, posting_date=today(),
            voucher_type='Journal Entry', user_remark='SYNTHETIC allocation race '+uuid4().hex,
            accounts=[dict(account=self.fixture['receivable_account'], party_type='Customer',
                party=customer, debit_in_account_currency=1000, cost_center=center),
                dict(account=cash, credit_in_account_currency=1000, cost_center=center)]))
        journal.insert()
        journal.submit()
        promises = []
        for amount in amounts:
            request = service.validate_request('Synthetic allocation race '+uuid4().hex,
                                               'GENERAL_RECOVERY', amount, add_days(today(), future_days))
            promises.append(service.create_commitment(self.fixture['accounts'][0], request)['commitment'])
        payments = [base.ForecastIntegration.receipt(self, today(), 100) for _ in amounts]
        f.db.commit()
        return promises, payments

    def race(self, operations, expected=None):
        context = multiprocessing.get_context('spawn')
        barrier, results = context.Barrier(2), context.Queue()
        processes = [context.Process(target=allocate, args=(values, barrier, results)) for values in operations]
        for process in processes:
            process.start()
        try:
            output = [results.get(timeout=60) for _ in processes]
        except Empty:
            self.fail('Financial writer timed out')
        finally:
            for process in processes:
                process.join(timeout=5)
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=5)
            results.close()
        self.f.db.rollback()
        self.assertEqual(sorted(row['status'] for row in output), sorted(expected or ['REJECTED', 'SUCCESS']), output)
        self.assertTrue(all(process.exitcode == 0 for process in processes))
        return output

    def test_same_receipt_cannot_fund_two_promises(self):
        promises, payments = self.fixtures([100, 100])
        baseline = self.contents()
        self.race([dict(payment=payments[0].name, promise=promise, company=self.fixture['company'])
                   for promise in promises])
        f = self.f
        rows = f.get_all('Recovery Payment Allocation', filters=dict(payment_entry=payments[0].name,
                         allocation_status='Active'), fields=['allocated_amount', 'commitment'])
        self.assertEqual(len(rows), 1)
        self.assertEqual(float(rows[0].allocated_amount), 100)
        self.assertEqual(sum(float(f.db.get_value('Customer Payment Commitment', name, 'received_amount'))
                             for name in promises), 100)
        self.assertEqual(self.contents(), baseline)

    def test_two_receipts_cannot_overpay_same_promise(self):
        promises, payments = self.fixtures([100, 100])
        baseline = self.contents()
        self.race([dict(payment=payment.name, promise=promises[0], company=self.fixture['company'])
                   for payment in payments])
        f = self.f
        promise = f.get_doc('Customer Payment Commitment', promises[0])
        self.assertEqual((float(promise.received_amount), float(promise.remaining_amount)), (100, 0))
        rows = f.get_all('Recovery Payment Allocation', filters=dict(commitment=promise.name,
                         allocation_status='Active'), fields=['allocated_amount'])
        self.assertEqual(len(rows), 1)
        self.assertEqual(float(rows[0].allocated_amount), 100)
        self.assertEqual(self.contents(), baseline)

    def test_confirmed_advance_is_used_once_and_never_exceeds_confirmation(self):
        from payment_recovery.commitments import instructions
        f = self.f
        settings = f.get_single('Payment Recovery Settings')
        settings.update(dict(enable_payment_instructions=1, enable_advance_allocation=1))
        settings.save()
        promises, payments = self.fixtures([100, 100], future_days=7)
        f.set_user(self.fixture['manager'])
        confirmed = instructions.confirm_payment(payments[0].name, 'GENERAL_RECOVERY', 50,
            'Synthetic confirmed advance race', target_commitment=promises[0], company=self.fixture['company'])
        f.db.commit()
        baseline = self.contents()
        operation = dict(instruction=confirmed['instruction'], company=self.fixture['company'])
        self.race([operation, operation], expected=['SUCCESS', 'COMPLETED'])
        rows = f.get_all('Recovery Payment Allocation', filters=dict(payment_entry=payments[0].name,
                         allocation_status='Active'), fields=['allocated_amount', 'commitment'])
        self.assertEqual(len(rows), 1)
        self.assertEqual(float(rows[0].allocated_amount), 50)
        self.assertEqual(rows[0].commitment, promises[0])
        self.assertEqual(float(f.db.get_value('Customer Payment Commitment', promises[0], 'received_amount')), 50)
        self.assertEqual(float(f.db.get_value('Customer Payment Commitment', promises[1], 'received_amount')), 0)
        self.assertEqual(self.contents(), baseline)

    def test_same_approved_agreement_generates_one_native_installment(self):
        from frappe.utils import today
        from payment_recovery.commitments import agreements
        f = self.f
        settings = f.get_single('Payment Recovery Settings')
        settings.update(dict(enable_recurring_commitments=1, enable_installment_generation=1))
        settings.save()
        self.fixtures([100])
        f.set_user(self.fixture['manager'])
        config = dict(agreement_title='Synthetic generation race '+uuid4().hex,
            agreement_model='Fixed Outstanding', installment_amount=100, agreement_amount=100,
            start_date=today(), end_date=today(), frequency='Daily', interval=1,
            purpose_code='GENERAL_RECOVERY')
        preview = agreements.preview_agreement(self.fixture['accounts'][0], config, company=self.fixture['company'])
        created = agreements.create_agreement(self.fixture['accounts'][0], config,
            preview['schedule_fingerprint'], company=self.fixture['company'])
        f.set_user('Administrator')
        for action in ('Approve', 'Activate'):
            agreements.transition_agreement(created['agreement'], action, created['schedule_fingerprint'],
                'Synthetic independent generation approval', company=self.fixture['company'])
        f.db.commit()
        baseline = self.contents()
        operation = dict(agreement=created['agreement'], company=self.fixture['company'])
        self.race([operation, operation], expected=['GENERATED', 'ALREADY_GENERATED'])
        rows = f.get_all('Customer Payment Commitment', filters=dict(recurring_agreement=created['agreement']),
                        fields=['installment_number', 'promised_amount', 'remaining_amount'])
        self.assertEqual(len(rows), 1)
        self.assertEqual((int(rows[0].installment_number), float(rows[0].promised_amount),
                          float(rows[0].remaining_amount)), (1, 100, 100))
        self.assertEqual(self.contents(), baseline)


if __name__ == '__main__':
    unittest.main(verbosity=2)
