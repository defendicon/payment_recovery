import frappe

from payment_recovery.security.roles import MASTER_READER


def restricted_reader(user=None):

    user = user or frappe.session.user

    if user == "Administrator":

        return False

    return MASTER_READER in frappe.get_roles(user)


def explicit_values(doctype, user=None):

    user = user or frappe.session.user

    if doctype not in ("Company", "Customer"):

        return set()

    return set(
        frappe.get_all(
            "User Permission",
            filters={
                "user": user,
                "allow": doctype,
                "apply_to_all_doctypes": 1,
            },
            pluck="for_value",
        )
    )


def allowed_values(doctype, user=None):

    user = user or frappe.session.user

    from payment_recovery.security.policies import can

    if not can("view_dashboard", user):

        return set()

    companies = explicit_values(
        "Company",
        user,
    )

    customers = explicit_values(
        "Customer",
        user,
    )

    if not companies or not customers:

        return set()

    if doctype == "Company":

        return companies

    if doctype == "Customer":

        return customers

    return set()


def master_query(doctype, user=None):

    user = user or frappe.session.user

    if not restricted_reader(user):

        return ""

    values = allowed_values(
        doctype,
        user,
    )

    if not values:

        return "1=0"

    escaped = ", ".join(
        frappe.db.escape(value)
        for value in sorted(values)
    )

    return (
        f"`tab{doctype}`.name IN ({escaped})"
    )


def company_query(user=None):

    return master_query(
        "Company",
        user,
    )


def customer_query(user=None):

    return master_query(
        "Customer",
        user,
    )


def document_permission(
    doc,
    user=None,
    ptype=None,
    permission_type=None,
    **kwargs,
):

    user = user or frappe.session.user

    if not restricted_reader(user):

        # Do not override permissions belonging to other roles.
        return True

    action = ptype or permission_type or "read"

    if action not in ("read", "select"):

        return False

    if doc.doctype not in ("Company", "Customer"):

        return False

    if doc.name not in allowed_values(
        doc.doctype,
        user,
    ):

        return False

    # Native ERPNext permissions must still grant access.
    return True
