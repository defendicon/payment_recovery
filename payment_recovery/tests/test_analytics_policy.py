"""Phase 7 financial contracts: site-free; no report/API availability claim."""
from datetime import date,datetime,timedelta
from decimal import Decimal
import unittest
from payment_recovery.analytics import policy as p,metrics as m


class FilterTests(unittest.TestCase):
    def parse(self,values=None,dataset='portfolio'):
        return p.parse_filters(dataset,values or {},today=date(2026,12,4))

    def test_default_inclusive_calendar_window_and_immutable_filters(self):
        filters=self.parse()
        self.assertEqual((filters.as_of,filters.to_date,filters.from_date),
            (date(2026,12,4),date(2026,12,4),date(2026,11,5)))
        self.assertEqual((filters.page,filters.page_size,filters.offset),(1,50,0))
        with self.assertRaises(AttributeError):filters.page=2

    def test_leap_year_366_day_inclusive_boundary(self):
        result=self.parse({'from_date':'2024-01-01','to_date':'2024-12-31','as_of':'2024-12-31'})
        self.assertEqual((result.to_date-result.from_date).days+1,366)
        with self.assertRaises(ValueError):self.parse({'from_date':'2023-12-31','to_date':'2024-12-31'})

    def test_future_inverted_and_unbounded_dates_fail(self):
        for values in ({'as_of':'2026-12-05'},{'to_date':'2026-12-05'},
            {'from_date':'2026-12-04','to_date':'2026-12-03'},
            {'from_date':'2025-01-01','to_date':'2026-12-04'}):
            with self.subTest(values=values),self.assertRaises(ValueError):self.parse(values)

    def test_schedule_windows_can_include_future_due_dates_without_future_as_of(self):
        self.assertEqual(self.parse({'to_date':'2027-01-01'},'commitments').to_date,date(2027,1,1))
        for dataset in ('collections','communications','escalations','credit_risk'):
            with self.subTest(dataset=dataset),self.assertRaises(ValueError):
                self.parse({'to_date':'2027-01-01'},dataset)
        with self.assertRaises(ValueError):self.parse({'to_date':'2028-01-01'},'commitments')
        with self.assertRaises(ValueError):self.parse({'as_of':'2027-01-01'},'commitments')

    def test_strict_dates_reject_datetime_noncanonical_and_impossible(self):
        for value in ('2026-1-01','2026-02-30',datetime(2026,12,4),'2026-12-04T00:00:00',True):
            with self.subTest(value=value),self.assertRaises(ValueError):self.parse({'as_of':value})

    def test_unknown_filters_and_datasets_cannot_request_bypass(self):
        for values in ({'ignore_permissions':True},{'user':'Administrator'},
                       {'prepared_report_name':'guessed'},'{}',[]):
            with self.subTest(values=values),self.assertRaises(ValueError):
                p.parse_filters('portfolio',values,today=date(2026,12,4))
        for dataset in ('SQL',None,[]):
            with self.subTest(dataset=dataset),self.assertRaises(ValueError):self.parse(dataset=dataset)

    def test_pagination_is_strict_and_bounded(self):
        self.assertEqual(self.parse({'page':'2','page_size':'100'}).offset,100)
        for values in ({'page':True},{'page':0},{'page_size':0},{'page_size':201},
                       {'page':500,'page_size':200},{'page_size':'５０'},{'page':1.0}):
            with self.subTest(values=values),self.assertRaises(ValueError):self.parse(values)

    def test_status_grouping_and_dimensions_are_dataset_specific(self):
        self.assertEqual(self.parse({'group_by':'purpose','purpose_code':'GENERAL_RECOVERY'},'collections').group_by,'purpose')
        for dataset,values in [('portfolio',{'status':'Sent'}),('collections',{'status':'Cancelled'}),
                ('portfolio',{'payment_mode':'Bank'}),('credit_risk',{'purpose_code':'GENERAL_RECOVERY'}),
                ('commitments',{'group_by':'snapshot'}),('portfolio',{'priority':'Low'})]:
            with self.subTest(dataset=dataset),self.assertRaises(ValueError):self.parse(values,dataset)

    def test_names_allow_native_quotes_and_unicode_without_control_characters(self):
        result=self.parse({'customer':"QA O'Example — کمپنی",'company':' QA Company '})
        self.assertEqual(result.company,'QA Company')
        for value in ('A\nB','A\x00B','A'*141,{},'   '):
            with self.subTest(value=value),self.assertRaises(ValueError):self.parse({'customer':value})
        self.assertIn('current',self.parse(dataset='collections').time_basis.lower())


class ReadScopeTests(unittest.TestCase):
    def test_customer_scope_only_narrows_and_restores_identity_memos_after_failure(self):
        from payment_recovery.security.read_scope import (
            ACCOUNT_SCOPE, CUSTOMER_SCOPE, IDENTITY_FACTS, customer_read_scope, scoped_read)
        with self.assertRaises(RuntimeError):
            with customer_read_scope('Synthetic A'):
                self.fail('Mutation callers cannot opt into a customer read memo')

        @scoped_read
        def read():
            ACCOUNT_SCOPE.get()['outer'] = 'broader identity'
            IDENTITY_FACTS.get()['outer'] = 'broader binding'
            with self.assertRaisesRegex(RuntimeError, 'synthetic'):
                with customer_read_scope('Synthetic A'):
                    self.assertEqual(ACCOUNT_SCOPE.get(), {})
                    self.assertEqual(IDENTITY_FACTS.get(), {})
                    self.assertEqual(CUSTOMER_SCOPE.get(), 'Synthetic A')
                    with customer_read_scope(None):
                        self.assertEqual(CUSTOMER_SCOPE.get(), 'Synthetic A')
                    with self.assertRaises(ValueError):
                        with customer_read_scope('Synthetic B'):
                            self.fail('A nested read cannot switch customers')
                    raise RuntimeError('synthetic read failure')
            self.assertIsNone(CUSTOMER_SCOPE.get())
            self.assertEqual(ACCOUNT_SCOPE.get(), {'outer': 'broader identity'})
            self.assertEqual(IDENTITY_FACTS.get(), {'outer': 'broader binding'})
        read()
        self.assertIsNone(CUSTOMER_SCOPE.get())
        self.assertIsNone(ACCOUNT_SCOPE.get())
        self.assertIsNone(IDENTITY_FACTS.get())

    def test_identity_facts_are_fresh_outside_reports_and_reset_after_errors(self):
        from payment_recovery.security.read_scope import IDENTITY_FACTS, identity_fact, scoped_read
        calls = []

        def read():
            calls.append(1)
            return len(calls)

        self.assertEqual(identity_fact(('user', 'company'), read), 1)
        self.assertEqual(identity_fact(('user', 'company'), read), 2)

        @scoped_read
        def nested():
            self.assertEqual(identity_fact(('user', 'company'), read), 4)
            raise ValueError('Synthetic nested failure')

        @scoped_read
        def run():
            self.assertEqual(identity_fact(('user', 'company'), read), 3)
            self.assertEqual(identity_fact(('user', 'company'), read), 3)
            with self.assertRaises(ValueError):
                nested()
            self.assertEqual(identity_fact(('user', 'company'), read), 3)
            self.assertEqual(identity_fact(('user', 'other company'), read), 5)
            raise RuntimeError('Synthetic report failure')

        with self.assertRaises(RuntimeError):
            run()
        self.assertIsNone(IDENTITY_FACTS.get())
        self.assertEqual(identity_fact(('user', 'company'), read), 6)

    def test_execution_scope_is_discarded_on_error_and_nested_runs_are_isolated(self):
        from payment_recovery.security.read_scope import ACCOUNT_SCOPE, scoped_read
        @scoped_read
        def inner():
            self.assertEqual(ACCOUNT_SCOPE.get(), {})
            ACCOUNT_SCOPE.get()['different user'] = ('private identity',)
            raise ValueError('synthetic read failure')
        @scoped_read
        def outer():
            ACCOUNT_SCOPE.get()['current user'] = ('authorized identity',)
            with self.assertRaises(ValueError):
                inner()
            self.assertEqual(ACCOUNT_SCOPE.get(), {'current user': ('authorized identity',)})
            raise RuntimeError('synthetic outer failure')
        self.assertIsNone(ACCOUNT_SCOPE.get())
        with self.assertRaises(RuntimeError):
            outer()
        self.assertIsNone(ACCOUNT_SCOPE.get())


class MetricsTests(unittest.TestCase):
    def receipt(self,reference='QA-PE-1',amount='100',**changes):
        result=dict(reference=reference,company='QA Company',customer='QA Customer',currency='PKR',
            amount=amount,docstatus=1,is_opening='No',payment_type='Receive',party_type='Customer')
        result.update(changes);return result

    def instruction(self,**changes):
        result=dict(payment_entry='QA-PE-1',company='QA Company',customer='QA Customer',currency='PKR',
            status='Active',purpose_code='GENERAL_RECOVERY',confirmed_amount='30')
        result.update(changes);return result

    def test_decimal_precision_rounding_and_signed_zero(self):
        self.assertEqual(m.money('1.005'),Decimal('1.01'))
        self.assertEqual(m.money('-1.005'),Decimal('-1.01'))
        self.assertEqual(m.money(None),Decimal('0.00'))
        self.assertEqual(m.money(0.1)+m.money(0.2),Decimal('0.30'))

    def test_amounts_reject_nonfinite_bool_giant_or_non_numeric_values(self):
        for value in (True,'NaN','Infinity','-Infinity','bad','1e999999999','9'*129):
            with self.subTest(value=value),self.assertRaises(ValueError):m.money(value)
        with self.assertRaises(ValueError):m.positive('-0.01')
        with self.assertRaises(ValueError):m.positive(0,zero=False)

    def test_percent_handles_zero_and_valid_large_ratios_separately_from_money(self):
        self.assertIsNone(m.percent(0,0))
        self.assertEqual(m.percent(1,3),Decimal('33.33'))
        self.assertEqual(m.percent('1000000000000000000','0.01'),Decimal('10000000000000000000000.00'))

    def test_positions_distinguish_gross_credit_and_net_without_claiming_cash(self):
        result=m.position_totals([dict(position_key='QA-INVOICE',outstanding=70,currency='PKR'),
            dict(position_key='QA-UNALLOCATED',outstanding=-20,currency='PKR')],company_currency='PKR')
        self.assertEqual((result['gross_receivable'],result['unallocated_credit'],result['net_outstanding']),
                         (Decimal('70.00'),Decimal('20.00'),Decimal('50.00')))
        self.assertNotIn('actual_receipts',result)

    def test_positions_reject_duplicate_grain_and_unlike_currencies(self):
        row=dict(position_key='QA-POSITION',outstanding=100,currency='PKR')
        with self.assertRaises(ValueError):m.position_totals([row,row],company_currency='PKR')
        with self.assertRaises(ValueError):m.position_totals([row,{**row,'position_key':'USD','currency':'USD'}],company_currency='PKR')
        self.assertEqual(m.position_totals([],company_currency='PKR')['net_outstanding'],Decimal('0.00'))

    def test_aging_boundary_inclusivity_and_unknown_due_dates(self):
        as_of=date(2026,12,4)
        expected={-1:'Not Due',0:'0-30',30:'0-30',31:'31-60',60:'31-60',61:'61-90',90:'61-90',91:'91-120',120:'91-120',121:'121+'}
        for days,bucket in expected.items():
            with self.subTest(days=days):self.assertEqual(m.aging_bucket(as_of-timedelta(days=days),as_of),bucket)
        self.assertEqual(m.aging_bucket(None,as_of),'Unknown Due Date')

    def test_only_positive_submitted_nonopening_customer_receipts_count(self):
        rows=[self.receipt(),self.receipt('Draft',500,docstatus=0),self.receipt('Cancelled',500,docstatus=2),
            self.receipt('Opening',500,is_opening='Yes'),self.receipt('Pay',500,payment_type='Pay'),
            self.receipt('Supplier',500,party_type='Supplier'),self.receipt('Zero',0),self.receipt('Negative',-1)]
        result=m.receipt_totals(rows,company_currency='PKR')
        self.assertEqual((result['actual_receipts'],result['receipt_count']),(Decimal('100.00'),1))
        self.assertEqual(result['by_historical_officer'],{m.UNKNOWN_OFFICER:Decimal('100.00')})

    def test_receipts_reject_duplicate_joins_bad_state_and_missing_scope(self):
        row=self.receipt()
        with self.assertRaises(ValueError):m.receipt_totals([row,row],company_currency='PKR')
        for changes in ({'docstatus':True},{'is_opening':'unknown'},{'currency':'USD'},{'customer':None},{'company':None}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                m.receipt_totals([self.receipt(**changes)],company_currency='PKR')

    def test_receipt_dimensions_do_not_invent_historical_current_assignment(self):
        result=m.receipt_totals([self.receipt(amount=75,historical_officer='Ambiguous Assignment',payment_mode='Cash'),
            self.receipt('QA-PE-2',25,historical_officer='Unassigned'),
            self.receipt('QA-PE-3',10)],company_currency='PKR')
        self.assertEqual(result['actual_receipts'],Decimal('110.00'))
        self.assertEqual(result['by_historical_officer'][m.UNKNOWN_OFFICER],Decimal('10.00'))
        self.assertEqual(result['by_payment_mode']['Unspecified'],Decimal('35.00'))
        self.assertEqual(sum(result['by_customer'].values()),result['actual_receipts'])

    def test_partial_confirmed_purpose_preserves_unconfirmed_residual(self):
        result=m.receipt_purposes([self.receipt()],[self.instruction()],company_currency='PKR')
        self.assertEqual(result,{'GENERAL_RECOVERY':Decimal('30.00'),m.UNCONFIRMED_PURPOSE:Decimal('70.00')})
        self.assertEqual(sum(result.values()),Decimal('100.00'))

    def test_absent_revoked_and_full_confirmed_purpose(self):
        self.assertEqual(m.receipt_purposes([self.receipt()],[],company_currency='PKR'),{m.UNCONFIRMED_PURPOSE:Decimal('100.00')})
        self.assertEqual(m.receipt_purposes([self.receipt()],[self.instruction(status='Revoked')],company_currency='PKR'),{m.UNCONFIRMED_PURPOSE:Decimal('100.00')})
        self.assertEqual(m.receipt_purposes([self.receipt()],[self.instruction(confirmed_amount=100)],company_currency='PKR'),{'GENERAL_RECOVERY':Decimal('100.00')})

    def test_purpose_overconfirmation_and_cross_scope_fail_closed(self):
        for changes in ({'confirmed_amount':101},{'customer':'Outside'},{'company':'Other'},
            {'currency':'USD'},{'purpose_code':'Guessed'},{'payment_entry':'Outside'}, {'status':'Unknown'}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                m.receipt_purposes([self.receipt()],[self.instruction(**changes)],company_currency='PKR')
        with self.assertRaises(ValueError):m.receipt_purposes([self.receipt()],[self.instruction(),self.instruction()],company_currency='PKR')

    def test_target_calendar_proration_and_overachievement(self):
        result=m.target_progress(310,'2026-12-01','2026-12-31','2026-12-10',125)
        self.assertEqual((result['target_to_date'],result['target_remaining'],result['shortfall_to_date']),
                         (Decimal('100.00'),Decimal('185.00'),Decimal('0.00')))
        self.assertEqual(result['achievement_percent'],Decimal('40.32'))
        result=m.target_progress(100,'2026-12-01','2026-12-31','2027-01-01',125)
        self.assertEqual(result['target_remaining'],Decimal('0.00'))
        self.assertEqual(result['achievement_percent'],Decimal('125.00'))

    def test_target_future_zero_elapsed_and_end_day_not_yet_completed(self):
        result=m.target_progress(100,'2026-12-01','2026-12-31','2026-11-30',0)
        self.assertEqual(result['target_to_date'],Decimal('0.00'))
        self.assertFalse(m.target_progress(100,'2026-12-01','2026-12-31','2026-12-31',0)['period_completed'])
        with self.assertRaises(ValueError):m.target_progress(100,'2026-12-01','2026-12-31','2026-11-30',1)
        with self.assertRaises(ValueError):m.target_progress(0,'2026-12-01','2026-12-31','2026-12-04',0)

    def test_completed_forecast_errors_preserve_gross_capped_and_zero_cap(self):
        result=m.forecast_accuracy(200,0,125,'2026-12-03','2026-12-04')
        self.assertEqual((result['forecast_error'],result['absolute_error'],result['capped_forecast_error']),
                         (Decimal('-75.00'),Decimal('75.00'),Decimal('125.00')))
        self.assertEqual(result['final_realization_percent'],Decimal('62.50'))

    def test_incomplete_forecast_does_not_invent_final_error_or_old_caps(self):
        result=m.forecast_accuracy(200,None,125,'2026-12-04','2026-12-04')
        self.assertIsNone(result['forecast_error']);self.assertIsNone(result['capped_forecast_error'])
        self.assertIsNone(result['final_realization_percent']);self.assertEqual(result['realization_percent'],Decimal('62.50'))
        result=m.forecast_accuracy(0,None,125,'2026-12-03','2026-12-04')
        self.assertIsNone(result['realization_percent']);self.assertIsNone(result['balance_capped_projection'])
        with self.assertRaises(ValueError):m.forecast_accuracy(100,101,0,'2026-12-03','2026-12-04')


if __name__=='__main__':unittest.main()
