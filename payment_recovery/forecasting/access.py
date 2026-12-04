"""Phase 5 native document access controls."""

import frappe

from payment_recovery.security.policies import can
from payment_recovery.security.document_access import allowed_accounts

TARGET = "Recovery Target"
SNAPSHOT = "Recovery Forecast Snapshot"
ACCOUNT = "Customer Recovery Account"
RETENTION_EVENT = "Recovery Forecast Retention Event"


def management_allowed(user, company):

    if not can("manage_settings", user):
        return False

    configured = frappe.db.get_single_value(
        "Payment Recovery Settings", "company"
    )

    if not company or company != configured:
        return False

    return bool(frappe.has_permission(
        "Company",
        "read",
        doc=company,
        user=user,
        ignore_share_permissions=True,
    ))


def account_scope(user, company):

    names = allowed_accounts(user)

    if not names:
        return set()

    return set(frappe.get_all(
        ACCOUNT,
        filters={
            "name": ["in", names],
            "company": company,
        },
        pluck="customer",
        limit_page_length=0,
    ))


def full_company_scope(user, company):

    # Compare account identities, not customers; duplicate customers must not
    # hide inaccessible accounts. Cost is independent of snapshot history.
    if not can("view_company_customers", user):
        return False
    names = set(frappe.get_all(
        ACCOUNT, filters={"company": company},
        pluck="name", limit_page_length=0,
    ))
    return names.issubset(set(allowed_accounts(user)))


def target_allowed(doc, user):

    if not management_allowed(user, doc.company):
        return False

    if doc.target_scope == "Customer":
        return bool(
            doc.customer
            and doc.customer in account_scope(
                user, doc.company
            )
        )

    if doc.target_scope in ("Company", "Officer"):
        return full_company_scope(
            user, doc.company
        )

    return False


def snapshot_allowed(doc, user):

    # Immutable payload integrity is enforced on insertion and evaluation.
    # Authorization is company-wide, identically for direct reads and lists.
    return management_allowed(user, doc.company) and full_company_scope(
        user, doc.company
    )


def deny_access():
    # False permits Frappe's legacy DocShare fallback after this hook.
    frappe.throw("Forecast scope access denied.", frappe.PermissionError)


def require_native_permission(doctype, action, user):
    if not frappe.has_permission(
        doctype, action, user=user, ignore_share_permissions=True
    ):
        deny_access()


def reject_legacy_shares(doctype, user):
    # DatabaseQuery ORs shares around permission_query_conditions. Fail closed
    # without deleting shares or changing global framework behavior.
    from frappe.share import get_shared

    if user != "Administrator" and get_shared(doctype, user, limit=1):
        frappe.throw(
            "Forecast access is unavailable while legacy document shares exist.",
            frappe.PermissionError,
        )


def target_permission(
    doc, user=None, ptype=None,
    permission_type=None, **kwargs
):

    user = user or frappe.session.user
    action = ptype or permission_type or "read"

    if action not in (
        "read", "select", "report",
        "create", "write"
    ):
        deny_access()

    require_native_permission(TARGET, action, user)
    if action in ("read", "select", "report"):
        reject_legacy_shares(TARGET, user)
    if action == "create" and doc.is_new() and (
        not doc.get("target_scope")
        or (not doc.get("company") and not doc.get("customer")
            and not doc.get("assigned_user"))
    ):
        company = doc.get("company") or frappe.db.get_single_value(
            "Payment Recovery Settings", "company"
        )
        if not management_allowed(user, company):
            deny_access()
        return True

    if not target_allowed(doc, user):
        deny_access()

    return True


def snapshot_permission(
    doc, user=None, ptype=None,
    permission_type=None, **kwargs
):

    user = user or frappe.session.user
    action = ptype or permission_type or "read"

    if action not in ("read", "select", "report"):
        deny_access()

    require_native_permission(doc.doctype, action, user)
    reject_legacy_shares(doc.doctype, user)
    if not snapshot_allowed(doc, user):
        deny_access()

    return True


def target_query(user=None):

    user = user or frappe.session.user

    company = frappe.db.get_single_value(
        "Payment Recovery Settings", "company"
    )

    reject_legacy_shares(TARGET, user)
    if not management_allowed(user, company):
        deny_access()

    table = "`tabRecovery Target`"

    company_sql = frappe.db.escape(company)

    if full_company_scope(user, company):
        return f"{table}.company = {company_sql}"

    customers = account_scope(user, company)

    if not customers:
        return "1=0"

    values = ", ".join(
        frappe.db.escape(customer)
        for customer in sorted(customers)
    )

    return (
        f"{table}.company = {company_sql}"
        f" AND {table}.target_scope = 'Customer'"
        f" AND {table}.customer IN ({values})"
    )


def company_management_query(doctype, user=None):
    user = user or frappe.session.user
    company = frappe.db.get_single_value(
        "Payment Recovery Settings", "company"
    )
    reject_legacy_shares(doctype, user)
    if not (
        management_allowed(user, company)
        and full_company_scope(user, company)
    ):
        deny_access()
    return f"`tab{doctype}`.company = " + frappe.db.escape(company)


def snapshot_query(user=None):
    return company_management_query(SNAPSHOT, user)


def retention_event_query(user=None):
    return company_management_query(RETENTION_EVENT, user)


def retention_event_permission(doc, user=None, ptype=None,
                               permission_type=None, **kwargs):
    return snapshot_permission(
        doc, user=user, ptype=ptype, permission_type=permission_type, **kwargs
    )


def prevent_forecast_share(doc, method=None):

    if doc.share_doctype in (TARGET, SNAPSHOT, RETENTION_EVENT):

        frappe.throw(
            "Forecast documents cannot be shared directly.",
            frappe.PermissionError,
        )


def require_full_company(settings):

    user = frappe.session.user

    if not management_allowed(user, settings.company):
        frappe.throw(
            "Forecast management access denied.",
            frappe.PermissionError,
        )

    if not full_company_scope(user, settings.company):
        frappe.throw(
            "Full company recovery access is required.",
            frappe.PermissionError,
        )
