"""Fail closed when native money precision differs from the cent-based contract.

Do not change System Settings, Currency, custom fields or existing amounts. This
is an operational compatibility check, not a new rounding or conversion policy.
Native configuration and historical document access remain available for review.
"""
import frappe
from frappe import _
from frappe.model.meta import get_field_precision


# Amounts consumed by financial adapters. Rates/quantities/FX percentages have
# separate precision and must not be mistaken for monetary principal amounts.
SOURCE_AMOUNTS = {
    'GL Entry': ('debit', 'credit'),
    'Payment Ledger Entry': ('amount', 'amount_in_account_currency'),
    'Payment Entry': ('base_received_amount', 'base_paid_amount'),
    'Journal Entry Account': ('debit', 'credit'),
    'Sales Invoice': ('base_grand_total', 'outstanding_amount'),
    'Sales Order': ('base_grand_total',),
    'Delivery Note': ('base_grand_total', 'base_net_total'),
    'Delivery Note Item': ('amount',),
    'Sales Invoice Item': ('amount',),
}
RECOVERY_AMOUNTS = {
    'Customer Recovery Account': ('outstanding_balance', 'invoice_overdue', 'last_payment_amount'),
    'Payment Recovery Follow-up': ('promised_amount',),
    'Customer Payment Commitment': ('promised_amount', 'received_amount', 'remaining_amount'),
    'Recovery Payment Allocation': ('allocated_amount',),
    'Recurring Payment Agreement': ('installment_amount', 'agreement_amount', 'expected_total'),
    'Recovery Payment Instruction': ('confirmed_amount',),
    'Credit Limit Request': ('financial_outstanding', 'sales_order_exposure', 'delivery_exposure', 'total_exposure', 'native_credit_limit', 'previous_approved_limit', 'requested_limit', 'exposure_at_decision'),
    'Temporary Credit Request': ('permanent_limit', 'native_credit_limit', 'additional_limit', 'effective_limit', 'exposure_at_request', 'exposure_at_decision'),
    'Credit Hold Request': ('financial_outstanding', 'exposure_at_request', 'exposure_at_decision'),
    'Credit Risk Register': ('credit_exposure', 'effective_approved_limit', 'risk_amount'),
    'Recovery Target': ('target_amount',),
    'Recovery Forecast Snapshot': ('committed_amount', 'scheduled_amount', 'estimated_amount', 'projected_amount', 'overdue_amount'),
    'Recovery Sales Policy': ('overdue_threshold', 'broken_threshold'),
    'Recovery Sales Exception': ('maximum_exposure',),
    'Recovery Sales Decision': ('exposure', 'approved_limit'),
    'Payment Recovery Settings': ('minimum_balance', 'high_priority_balance', 'aging_overdue_threshold', 'aging_30_threshold', 'aging_60_threshold', 'aging_90_threshold', 'aging_credit_threshold'),
    'Recovery Company Settings': ('minimum_balance', 'high_priority_balance', 'aging_overdue_threshold', 'aging_30_threshold', 'aging_60_threshold', 'aging_90_threshold', 'aging_credit_threshold'),
    'Recovery Communication Rule': ('min_outstanding',),
    'Recovery Escalation Rule': ('min_outstanding',),
}


def require_supported_precision(company, *, account_currency=None):
    """Validate native effective Currency precision and explicit field overrides.

    Use Frappe's resolver: explicit Currency precision takes precedence over the
    number format, including its per-currency format option. No cache of our own
    may outlive native cache invalidation. Call before reading/rounding amounts.
    """
    currency = frappe.db.get_value('Company', company, 'default_currency')
    if not currency or (account_currency is not None and account_currency != currency):
        frappe.throw(_('Recovery company currency configuration requires review.'))
    fields = [frappe._dict(fieldtype='Currency', precision=None)]
    for doctype, names in (SOURCE_AMOUNTS | RECOVERY_AMOUNTS).items():
        meta = frappe.get_meta(doctype)
        fields.extend(meta.get_field(name) for name in names)
    # Every implicit field resolves against the same currency. Resolve that once
    # per call; repeated native locale/default lookups add queries to portfolios.
    native_precision = get_field_precision(fields[0], currency=currency)
    for field in fields:
        if (field is None or field.fieldtype != 'Currency'
                or (get_field_precision(field, currency=currency)
                    if field.precision else native_precision) != 2):
            frappe.throw(_('Payment Recovery supports two-decimal monetary precision only. '
                'The native currency or amount-field precision requires a compatibility review. '
                'Keep affected recovery automation and sales policies OFF; do not change accounting settings to bypass this check.'))
    return currency
