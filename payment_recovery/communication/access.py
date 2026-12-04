"""Native communication scope checks, including legacy-share fail-closed rules."""
import frappe
from payment_recovery.security.policies import can
from payment_recovery.security.document_access import allowed_accounts

CONFIG = frozenset({'Recovery Communication Policy', 'Recovery Communication Template', 'Recovery Escalation Rule', 'Recovery Communication Rule'})
SCOPED = frozenset({'Recovery Contact Consent', 'Recovery Communication Message',
                    'Recovery Communication Event', 'Recovery Escalation', 'Recovery Escalation Event', 'Recovery Webhook Receipt'})
PROTECTED = CONFIG | SCOPED


def deny():
    frappe.throw('Communication scope access denied.', frappe.PermissionError)


def company_allowed(company, user, manage=False):
    configured = frappe.db.get_single_value('Payment Recovery Settings', 'company')
    return bool(company and company == configured and can(
        'manage_settings' if manage else 'view_dashboard', user
    ) and frappe.has_permission('Company', 'read', doc=company, user=user,
                               ignore_share_permissions=True))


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
    if doc.doctype in CONFIG:
        manage = doc.doctype == 'Recovery Communication Policy' or action not in ('read','select','report')
        company = doc.get('company')
        if action == 'create' and doc.is_new() and not company:
            company = frappe.db.get_single_value('Payment Recovery Settings', 'company')
        if not company_allowed(company, user, manage=manage):
            deny()
    elif (action not in ('read','select','report')
          or not company_allowed(doc.company, user)
          or doc.recovery_account not in allowed_accounts(user)):
        deny()
    return True


def query(doctype, user=None):
    user = user or frappe.session.user
    reject_shares(doctype, user)
    company = frappe.db.get_single_value('Payment Recovery Settings', 'company')
    manage = doctype == 'Recovery Communication Policy'
    if not company_allowed(company, user, manage=manage):
        return '1=0'
    base = f'`tab{doctype}`.company = ' + frappe.db.escape(company)
    if doctype in SCOPED:
        accounts = allowed_accounts(user)
        if not accounts:
            return '1=0'
        base += f' AND `tab{doctype}`.recovery_account IN (' + ','.join(
            frappe.db.escape(name) for name in accounts) + ')'
    return base


def policy_query(user=None):
    return query('Recovery Communication Policy', user)


def template_query(user=None):
    return query('Recovery Communication Template', user)


def consent_query(user=None):
    return query('Recovery Contact Consent', user)


def message_query(user=None):
    return query('Recovery Communication Message', user)


def event_query(user=None):
    return query('Recovery Communication Event', user)


def escalation_rule_query(user=None):
    return query('Recovery Escalation Rule', user)


def escalation_query(user=None):
    return query('Recovery Escalation', user)


def escalation_event_query(user=None):
    return query('Recovery Escalation Event', user)


def prevent_share(doc, method=None):
    if doc.share_doctype in PROTECTED:
        deny()


def communication_rule_query(user=None):
    return query('Recovery Communication Rule',user)


def webhook_receipt_query(user=None):
    return query('Recovery Webhook Receipt',user)
