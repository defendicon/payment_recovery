"""Native company/customer/source boundaries for sales policies and decisions."""
import frappe
from frappe import _

from payment_recovery.configuration.scope import permitted_companies
from payment_recovery.security.policies import can

POLICY = 'Recovery Sales Policy'
EVENT = 'Recovery Sales Decision'
EXCEPTION = 'Recovery Sales Exception'
PROTECTED = {POLICY, EVENT, EXCEPTION}


def deny():
    frappe.throw(_('Recovery sales policy access denied.'), frappe.PermissionError)


def company_allowed(company, user=None, *, manage=False):
    return company in permitted_companies(user, capability='manage_settings' if manage else 'view_audit')


def source_allowed(doc, user=None):
    from payment_recovery.enforcement.policy import DOCUMENTS
    user = user or frappe.session.user
    if not company_allowed(doc.company, user) or doc.sales_doctype not in DOCUMENTS:
        return False
    if not frappe.db.exists('Customer', doc.customer):
        return False
    source = frappe.db.get_value(doc.sales_doctype, doc.sales_document, ['company', 'customer'], as_dict=True)
    if not source and doc.get('outcome') == 'BLOCK':
        # Insert+submit can fail in one transaction, leaving no native draft.
        # Only full-company audit readers with native customer/type rights may
        # inspect the service-owned denial; no historic source is reconstructed.
        return bool(can('view_company_customers', user)
            and frappe.has_permission('Customer', 'read', doc=doc.customer, user=user, ignore_share_permissions=True)
            and frappe.has_permission(doc.sales_doctype, 'read', user=user, ignore_share_permissions=True))
    return bool(source and source.company == doc.company and source.customer == doc.customer
        and frappe.has_permission('Customer', 'read', doc=doc.customer, user=user, ignore_share_permissions=True)
        and frappe.has_permission(doc.sales_doctype, 'read', doc=doc.sales_document,
                                  user=user, ignore_share_permissions=True))


def reject_shares(doctype, user):
    from frappe.share import get_shared
    if user != 'Administrator' and get_shared(doctype, user, limit=1):
        deny()


def permission(doc, user=None, ptype=None, permission_type=None, **kwargs):
    user = user or frappe.session.user
    action = ptype or permission_type or 'read'
    reject_shares(doc.doctype, user)
    if not frappe.has_permission(doc.doctype, action, user=user, ignore_share_permissions=True):
        deny()
    if doc.doctype == POLICY:
        if action not in ('read', 'select', 'report', 'create', 'write') or not can('manage_settings', user):
            deny()
        if action == 'create' and doc.is_new() and not doc.get('company'):
            if not permitted_companies(user, capability='manage_settings'):
                deny()
        elif not company_allowed(doc.company, user, manage=True):
            deny()
    elif action not in ('read', 'select', 'report') or not source_allowed(doc, user):
        deny()
    return True


def query(doctype, user=None):
    user = user or frappe.session.user
    reject_shares(doctype, user)
    companies = permitted_companies(user, capability='manage_settings' if doctype == POLICY else 'view_audit')
    if not companies:
        return '1=0'
    scope = f'`tab{doctype}`.company IN (' + ','.join(frappe.db.escape(c) for c in companies) + ')'
    if doctype != POLICY:
        # Bound native list identities, including current customer/source revocation.
        # Never allow a DocShare or stale stored company to replace source scope.
        names = []
        candidates = frappe.get_all(doctype, filters={'company': ['in', companies]},
            fields=['name', 'company', 'customer', 'sales_doctype', 'sales_document'] +
                (['outcome'] if doctype == EVENT else []), limit_page_length=1001)
        if len(candidates) > 1000:
            frappe.throw(_('Sales history exceeds the native list safety limit. Use document-level audit access.'))
        names = [r.name for r in candidates if source_allowed(r, user)]
        return scope + ' AND `tab' + doctype + '`.name IN (' + ','.join(
            frappe.db.escape(n) for n in names) + ')' if names else '1=0'
    return scope


def policy_query(user=None):
    return query(POLICY, user)


def decision_query(user=None):
    return query(EVENT, user)


def exception_query(user=None):
    return query(EXCEPTION, user)


def prevent_share(doc, method=None):
    if doc.share_doctype in PROTECTED:
        deny()
