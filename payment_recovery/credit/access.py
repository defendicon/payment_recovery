import frappe

from payment_recovery.security.policies import can

REQUEST = "Credit Limit Request"


def allowed_company(user):

    if not can("view_company_customers", user):

        return None

    company = frappe.db.get_single_value(
        "Payment Recovery Settings",
        "company",
    )

    if not company:

        return None

    if not frappe.has_permission(
        "Company",
        "read",
        doc=company,
        user=user,
    ):

        return None

    return company


def request_query(user=None):

    user = user or frappe.session.user

    if user == "Administrator":
        return ""

    company = allowed_company(user)

    if not company:
        return "1=0"

    rows = frappe.get_all(
        REQUEST,
        filters={"company": company},
        fields=["name", "customer"],
        limit_page_length=0,
    )

    allowed = [
        row.name
        for row in rows
        if frappe.has_permission(
            "Customer",
            "read",
            doc=row.customer,
            user=user,
        )
    ]

    if not allowed:

        return "1=0"

    values = ", ".join(
        frappe.db.escape(name)
        for name in allowed
    )

    return (
        f"`tabCredit Limit Request`.name IN ({values})"
    )


def request_permission(
    doc,
    user=None,
    ptype=None,
    permission_type=None,
    **kwargs,
):

    user = user or frappe.session.user

    action = ptype or permission_type or "read"

    if action not in (
        "read", "select", "report"
    ):

        return False

    if user == "Administrator":

        return True

    company = allowed_company(user)

    if not company or doc.company != company:

        return False

    return bool(
        frappe.has_permission(
            "Customer",
            "read",
            doc=doc.customer,
            user=user,
        )
    )



# Temporary Credit Permission Controls

def temporary_request_query(user=None):

    user = user or frappe.session.user

    if user == "Administrator":
        return ""

    company = allowed_company(user)

    if not company:
        return "1=0"

    rows = frappe.get_all(
        "Temporary Credit Request",
        filters={"company": company},
        fields=["name", "customer"],
        limit_page_length=0,
    )

    allowed = [
        row.name
        for row in rows
        if frappe.has_permission(
            "Customer",
            "read",
            doc=row.customer,
            user=user,
        )
    ]

    if not allowed:
        return "1=0"

    values = ", ".join(
        frappe.db.escape(name)
        for name in allowed
    )

    return (
        f"`tabTemporary Credit Request`.name IN ({values})"
    )



# Credit Hold Permission Controls

def hold_request_query(user=None):

    user = user or frappe.session.user

    if user == "Administrator":
        return ""

    company = allowed_company(user)

    if not company:
        return "1=0"

    rows = frappe.get_all(
        "Credit Hold Request",
        filters={"company": company},
        fields=["name", "customer"],
        limit_page_length=0,
    )

    allowed = [
        row.name
        for row in rows
        if frappe.has_permission(
            "Customer",
            "read",
            doc=row.customer,
            user=user,
        )
    ]

    if not allowed:
        return "1=0"

    values = ", ".join(
        frappe.db.escape(name)
        for name in allowed
    )

    return (
        f"`tabCredit Hold Request`.name IN ({values})"
    )



# Credit Risk Register Security

def risk_register_query(user=None):

    user = user or frappe.session.user

    if user == "Administrator":
        return ""

    company = allowed_company(user)

    if not company:
        return "1=0"

    rows = frappe.get_all(
        "Credit Risk Register",
        filters={"company": company},
        fields=["name", "customer"],
        limit_page_length=0,
    )

    allowed = [
        row.name
        for row in rows
        if frappe.has_permission(
            "Customer",
            "read",
            doc=row.customer,
            user=user,
        )
    ]

    if not allowed:
        return "1=0"

    values = ", ".join(
        frappe.db.escape(name)
        for name in allowed
    )

    return (
        f"`tabCredit Risk Register`.name IN ({values})"
    )
