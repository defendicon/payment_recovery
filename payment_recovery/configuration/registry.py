"""Internal company registry; selection alone never authorizes financial access.

The legacy Single is the authoritative entry for its company. Additional company
settings must never duplicate that entry. No migration copies owner values, no
result cache survives a transaction, and no caller is silently switched to default.
Operational get_settings and company job dispatch use this adapter. Selection
never replaces native API/document/company permissions.
"""
import frappe
from frappe import _

from payment_recovery.configuration.context import current_company
from payment_recovery.configuration.policy import resolve_company, validate_account_binding

SINGLE = 'Payment Recovery Settings'
COMPANY_SETTINGS = 'Recovery Company Settings'


def default_company(*, lock=False):
    # A current read under the same lock serializes additional-company insertion
    # with changing the legacy default. The transaction owner commits/retries.
    return frappe.db.get_value('Singles', {'doctype': SINGLE, 'field': 'company'},
        'value', order_by='field', for_update=lock)


def configured_companies():
    """Trusted identity lookup, never a public list or authorization result."""
    default = default_company()
    companies = (frappe.get_all(COMPANY_SETTINGS, pluck='company', limit_page_length=0)
                 if frappe.db.table_exists(COMPANY_SETTINGS) else [])
    if default and default in companies:
        frappe.throw(_('Duplicate default-company settings require review.'))
    return sorted(set(companies) | ({default} if default else set()))


def resolve_receivable(settings, company):
    """Resolve only a blank link. Callers check company access before this lookup."""
    if not company or settings.company != company:
        frappe.throw(_('Select a valid recovery company first.'))
    if not settings.receivable_account:
        settings.receivable_account = frappe.db.get_value('Company', company, 'default_receivable_account')
    if not settings.receivable_account:
        frappe.throw(_('Set a Default Receivable Account for {0} or select a Receivable Account in Recovery Settings.').format(company))

    account = frappe.db.get_value('Account', settings.receivable_account,
        ['company', 'account_type', 'is_group', 'account_currency', 'disabled'], as_dict=True)
    try:
        validate_account_binding(company, account)
    except ValueError as exc:
        frappe.throw(_(str(exc)))
    if account.get('disabled'):
        frappe.throw(_('Select an enabled receivable account in Recovery Settings.'))
    currency = frappe.db.get_value('Company', company, 'default_currency')
    if not currency or account.account_currency != currency:
        frappe.throw(_('Recovery receivable account must use the company currency.'))
    return account


def read_settings(company=None):
    """Resolve exact internal settings; callers retain their capability checks."""
    default = default_company()
    try:
        selected = resolve_company(company, context=current_company(), default=default)
    except ValueError as exc:
        frappe.throw(_(str(exc)))
    if selected == default:
        if (frappe.db.table_exists(COMPANY_SETTINGS)
                and frappe.db.exists(COMPANY_SETTINGS, {'company': selected})):
            frappe.throw(_('Duplicate default-company settings require review.'))
        settings = frappe.get_single(SINGLE)
    else:
        if not frappe.db.table_exists(COMPANY_SETTINGS):
            frappe.throw(_('Recovery company is not configured.'), frappe.PermissionError)
        name = frappe.db.get_value(COMPANY_SETTINGS, {'company': selected}, 'name')
        if not name:
            frappe.throw(_('Recovery company is not configured.'), frappe.PermissionError)
        settings = frappe.get_doc(COMPANY_SETTINGS, name)
    account = resolve_receivable(settings, selected)
    if settings.doctype == COMPANY_SETTINGS and settings.company_currency != account.account_currency:
        frappe.throw(_('Recovery company currency configuration requires review.'))
    from payment_recovery.configuration.precision import require_supported_precision
    require_supported_precision(selected, account_currency=account.account_currency)
    return settings


def validate_legacy_identity(settings):
    """Keep one editable authority when the owner changes the Single's company."""
    # Preserve the old settings save path while new source awaits model sync.
    if not frappe.db.table_exists(COMPANY_SETTINGS):
        return
    default_company(lock=True)
    if settings.company and frappe.db.get_value(COMPANY_SETTINGS,
            {'company': settings.company}, 'name', for_update=True):
        frappe.throw(_('This company already has Recovery Company Settings. Keep its existing configuration source.'))
