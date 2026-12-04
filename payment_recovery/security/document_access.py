import frappe

from payment_recovery.security.policies import can


ACCOUNT = "Customer Recovery Account"

PROTECTED = (
    "Customer Recovery Account",
    "Payment Recovery Follow-up",
    "Customer Payment Commitment",
    "Recovery Payment Allocation",
)


def allowed_accounts(user=None):
    # Opt-in read-only reports reuse the same scope within one execution only.
    # All other callers, including mutation services, retain fresh reads.
    from payment_recovery.security.read_scope import ACCOUNT_SCOPE
    user = user or frappe.session.user
    cache = ACCOUNT_SCOPE.get()
    if cache is None:
        return _allowed_accounts_uncached(user)
    if user not in cache:
        cache[user] = tuple(_allowed_accounts_uncached(user))
    return list(cache[user])


def _allowed_accounts_uncached(user=None):

    user = user or frappe.session.user

    if not can("view_dashboard", user):
        return []

    company = frappe.db.get_single_value(
        "Payment Recovery Settings", "company"
    )

    if not company:
        return []

    if not frappe.has_permission(
        "Company", "read", doc=company, user=user
    , ignore_share_permissions=True):
        return []

    filters = {"company": company}

    if not can("view_company_customers", user):
        filters["assigned_user"] = user

    accounts = frappe.get_all(
        ACCOUNT,
        filters=filters,
        fields=["name", "customer"],
        limit_page_length=0,
    )

    return [
        row.name for row in accounts
        if frappe.has_permission(
            "Customer",
            "read",
            doc=row.customer,
            user=user,
         ignore_share_permissions=True)
    ]


def query_condition(doctype, user=None):

    user = user or frappe.session.user

    if user == "Administrator":
        return ""

    accounts = allowed_accounts(user)

    if not accounts:
        return "1=0"

    values = ", ".join(
        frappe.db.escape(name)
        for name in accounts
    )

    table = f"`tab{doctype}`"

    if doctype == ACCOUNT:
        return f"{table}.name IN ({values})"

    if doctype == "Recovery Payment Allocation":

        return (
            f"{table}.commitment IN ("
            "SELECT name "
            "FROM `tabCustomer Payment Commitment` "
            f"WHERE recovery_account IN ({values})"
            ")"
        )

    return (
        f"{table}.recovery_account IN ({values})"
    )


def account_query(user=None):
    return query_condition(ACCOUNT, user)


def followup_query(user=None):
    return query_condition(
        "Payment Recovery Follow-up", user
    )


def commitment_query(user=None):
    return query_condition(
        "Customer Payment Commitment", user
    )


def allocation_query(user=None):
    return query_condition(
        "Recovery Payment Allocation", user
    )


def document_permission(
    doc, user=None, ptype=None,
    permission_type=None, **kwargs
):

    user = user or frappe.session.user

    action = ptype or permission_type or "read"

    if user == "Administrator":
        return True

    if not can("view_dashboard", user):
        return False

    if action not in ("read", "select", "report"):
        return False

    if doc.doctype == ACCOUNT:

        account_name = doc.name

    elif doc.doctype == "Recovery Payment Allocation":

        account_name = frappe.db.get_value(
            "Customer Payment Commitment",
            doc.commitment,
            "recovery_account",
        )

    else:

        account_name = doc.recovery_account

    return bool(
        account_name
        and account_name in allowed_accounts(user)
    )


def settings_permission(
    doc, user=None, ptype=None,
    permission_type=None, **kwargs
):

    user = user or frappe.session.user

    return can("manage_settings", user)



def assignment_log_query(user=None):

    return query_condition(
        "Recovery Assignment Log", user
    )

def review_query(user=None):
    return query_condition("Recovery Financial Review", user)

def agreement_query(user=None):
    return query_condition("Recurring Payment Agreement", user)

def instruction_query(user=None):
    return query_condition("Recovery Payment Instruction", user)

def lifecycle_query(user=None):
    return query_condition("Recovery Lifecycle Request", user)
