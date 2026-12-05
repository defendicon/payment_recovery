"""Native credit reads retain configured company and current customer scope."""
import frappe

from payment_recovery.configuration.scope import permitted_companies

REQUEST = "Credit Limit Request"


def allowed_companies(user):
    return permitted_companies(user, capability="view_company_customers")


def deny_access():
    frappe.throw("Credit scope access denied.", frappe.PermissionError)


def reject_legacy_shares(doctype, user):
    from frappe.share import get_shared
    if user != "Administrator" and get_shared(doctype, user, limit=1):
        deny_access()


def credit_query(doctype, user=None):
    user = user or frappe.session.user
    reject_legacy_shares(doctype, user)
    companies = allowed_companies(user)
    if not companies:
        return "1=0"
    rows = frappe.get_all(doctype, filters={"company": ["in", companies]},
        fields=["name", "customer"], limit_page_length=0)
    allowed = [row.name for row in rows if frappe.has_permission(
        "Customer", "read", doc=row.customer, user=user, ignore_share_permissions=True)]
    if not allowed:
        return "1=0"
    values = ", ".join(frappe.db.escape(name) for name in allowed)
    return f"`tab{doctype}`.name IN ({values})"


def request_query(user=None):
    return credit_query(REQUEST, user)


def temporary_request_query(user=None):
    return credit_query("Temporary Credit Request", user)


def hold_request_query(user=None):
    return credit_query("Credit Hold Request", user)


def risk_register_query(user=None):
    return credit_query("Credit Risk Register", user)


def request_permission(doc, user=None, ptype=None, permission_type=None, **kwargs):
    user = user or frappe.session.user
    action = ptype or permission_type or "read"
    reject_legacy_shares(doc.doctype, user)
    if (action not in ("read", "select", "report")
            or doc.company not in allowed_companies(user)
            or not frappe.has_permission("Customer", "read", doc=doc.customer,
                                         user=user, ignore_share_permissions=True)):
        deny_access()
    return True
