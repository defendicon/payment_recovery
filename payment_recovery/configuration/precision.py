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
}
RECOVERY_AMOUNTS = {
    'Customer Recovery Account': ('outstanding_balance', 'invoice_overdue', 'last_payment_amount'),
    'Payment Recovery Follow-up': ('promised_amount',),
    'Customer Payment Commitment': ('promised_amount', 'received_amount', 'remaining_amount'),
    'Recovery Payment Allocation': ('allocated_amount',),
    'Payment Recovery Settings': ('minimum_balance', 'high_priority_balance'),
    'Recovery Company Settings': ('minimum_balance', 'high_priority_balance'),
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
                'Keep affected recovery automation OFF; do not change accounting settings to bypass this check.'))
    return currency
