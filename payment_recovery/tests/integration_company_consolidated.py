"""Currency-separated native/API company analytics; private rollback fixtures."""
import unittest

import frappe
from frappe.utils import today, add_days

from payment_recovery.analytics import consolidated
from payment_recovery.configuration.registry import COMPANY_SETTINGS
from payment_recovery.tests import integration_company_scope as scope
from payment_recovery.tests import integration_company_configuration as configuration


class ConsolidatedCompanyIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configuration.CompanyConfigurationIntegration.setUpClass.__func__(cls)
        from payment_recovery.tests.metadata import import_metadata
        import_metadata('report/recovery_consolidated_analytics/recovery_consolidated_analytics.json')
        frappe.db.commit()

    tearDownClass = classmethod(configuration.CompanyConfigurationIntegration.tearDownClass.__func__)
    contents = configuration.CompanyConfigurationIntegration.contents
    new_settings = configuration.CompanyConfigurationIntegration.new_settings
    grant_other_company = configuration.CompanyConfigurationIntegration.grant_other_company
    tearDown = configuration.CompanyConfigurationIntegration.tearDown
    setUp = scope.CompanyScopeIntegration.setUp
    raw = scope.CompanyScopeIntegration.raw
    grant = scope.CompanyScopeIntegration.grant

    def test_same_customer_promises_keep_full_currency_totals_and_native_report(self):
        from frappe.desk import query_report
        settings = frappe.get_doc(COMPANY_SETTINGS, self.other)
        settings.enabled = 1
        settings.save()
        due = add_days(today(), 300)
        self.raw('Customer Payment Commitment', commitment_currency='USD', promised_amount=123,
            remaining_amount=123, received_amount=0, promised_date=due, commitment_status='Upcoming')
        self.raw('Customer Payment Commitment', company=self.fixture['company'],
            account=self.fixture['accounts'][0], commitment_currency='PKR', promised_amount=456,
            remaining_amount=456, received_amount=0, promised_date=due, commitment_status='Upcoming')
        self.grant()
        filters = dict(dataset='commitments', companies=[self.other, self.fixture['company']],
            customer=self.customer, from_date=due, to_date=due, as_of=today())
        result = consolidated.run(filters)
        amounts = {row['currency']: row['remaining_amount'] for row in result['currency_totals']}
        self.assertEqual(amounts['USD'], 123)
        self.assertGreaterEqual(amounts['PKR'], 456)
        self.assertNotIn('total_amount', result)
        native = query_report.run('Recovery Consolidated Analytics', filters=filters,
            ignore_prepared_report=True, are_default_filters=False)
        self.assertEqual({row['company'] for row in native['result']}, set(filters['companies']))
        self.assertFalse(native.get('add_total_row'))

    def test_disabled_companies_have_metadata_only_and_no_numeric_zero_claims(self):
        self.grant()
        result = consolidated.run(dict(companies=[self.other]))
        self.assertEqual(result['currency_totals'], [])
        self.assertEqual(result['records'], [dict(company=self.other, currency='USD', status='DISABLED')])

    def test_selected_foreign_company_and_officer_are_denied_without_fallback(self):
        frappe.set_user(self.fixture['manager'])
        with self.assertRaises(frappe.PermissionError):
            consolidated.run(dict(companies=[self.fixture['company'], self.other]))
        frappe.set_user(self.fixture['officer'])
        with self.assertRaises(frappe.PermissionError):
            consolidated.run(dict(companies=[self.fixture['company']]))

    def test_invalid_selection_and_filters_are_rejected(self):
        self.grant()
        for values in (dict(companies=[self.other, self.other]), dict(companies=self.other),
                       dict(dataset=['collections']), dict(company=self.other),
                       dict(companies=[self.other], page=2)):
            with self.subTest(values=values), self.assertRaises(frappe.ValidationError):
                consolidated.run(values)


if __name__ == '__main__':
    unittest.main(verbosity=2)
