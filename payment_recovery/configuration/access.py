"""Native settings access requires management capability and native Company scope."""
import frappe
from frappe import _

from payment_recovery.configuration.registry import COMPANY_SETTINGS, SINGLE, default_company
from payment_recovery.configuration.context import current_company
from payment_recovery.security.policies import can


def deny():
    frappe.throw(_('Recovery company configuration access denied.'), frappe.PermissionError)


def reject_shares(user):
    from frappe.share import get_shared
    if user != 'Administrator' and get_shared(COMPANY_SETTINGS, user, limit=1):
        deny()


def allowed(company, user):
    return bool(company and can('manage_settings', user) and frappe.has_permission(
        'Company', 'read', doc=company, user=user, ignore_share_permissions=True))


def permission(doc, user=None, ptype=None, permission_type=None, **kwargs):
    user = user or frappe.session.user
    action = ptype or permission_type or 'read'
    reject_shares(user)
    if (action not in ('create', 'write', 'read', 'select', 'report')
            or not can('manage_settings', user)
            or not frappe.has_permission(COMPANY_SETTINGS, action, user=user,
                                        ignore_share_permissions=True)):
        deny()
    # The native new-form bootstrap has no selected company yet. Validation
    # requires its explicit company before any insertion can succeed.
    if not (action == 'create' and doc.is_new() and not doc.get('company')):
        if not allowed(doc.get('company'), user):
            deny()
    return True


def query(user=None):
    user = user or frappe.session.user
    reject_shares(user)
    if not can('manage_settings', user):
        return '1=0'
    # Native Company list permissions and app master-reader hooks remain active.
    companies = frappe.get_list('Company', pluck='name', user=user, limit_page_length=0)
    if not companies:
        return '1=0'
    return '`tabRecovery Company Settings`.company IN (' + ','.join(
        frappe.db.escape(company) for company in companies) + ')'


def legacy_access_allowed(settings, user=None):
    """Protect the default Single from additional-only managers and forged rebinds.

    Both the persisted owner company and proposed company require native scope.
    Empty initial configuration still requires management capability. This check
    has no dependency on the new table, preserving pre-schema settings saves.
    """
    from frappe.share import get_shared
    user = user or frappe.session.user
    if user != 'Administrator' and get_shared(SINGLE, user, limit=1):
        deny()
    if not can('manage_settings', user):
        return False
    companies = {default_company(), settings.get('company')} - {None, ''}
    for company in companies:
        if ((current_company() and company != current_company())
                or not allowed(company, user)):
            return False
    return True


def require_legacy_access(settings, user=None):
    # Controller validation must raise even for ignore_permissions saves. Native
    # boolean permission probes (including Desk sidebar boot) use the predicate;
    # legacy shares still raise above to prevent Frappe's share fallback.
    if not legacy_access_allowed(settings, user):
        deny()
