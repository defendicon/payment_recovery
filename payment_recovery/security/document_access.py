import frappe

from payment_recovery.security.policies import can
from payment_recovery.configuration.context import current_company
from payment_recovery.configuration.scope import permitted_companies
from payment_recovery.security.read_scope import CUSTOMER_SCOPE, identity_fact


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
    key = (user, current_company(), CUSTOMER_SCOPE.get())
    if key not in cache:
        cache[key] = tuple(_allowed_accounts_uncached(user))
    return list(cache[key])


def _allowed_accounts_uncached(user=None):

    user = user or frappe.session.user

    if not can("view_dashboard", user):
        return []

    companies = permitted_companies(user)
    if not companies:
        return []

    filters = {"company": ["in", companies]}
    if CUSTOMER_SCOPE.get():
        filters["customer"] = CUSTOMER_SCOPE.get()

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

    reject_legacy_shares(doctype, user)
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
            "EXISTS (SELECT 1 FROM `tabCustomer Payment Commitment` c"
            " JOIN `tabCustomer Recovery Account` a ON a.name = c.recovery_account"
            f" WHERE c.name = {table}.commitment AND a.name IN ({values})"
            " AND c.company = a.company AND c.customer = a.customer"
            f" AND {table}.company = a.company AND {table}.customer = a.customer)"
        )

    return (
        "EXISTS (SELECT 1 FROM `tabCustomer Recovery Account` a"
        f" WHERE a.name = {table}.recovery_account AND a.name IN ({values})"
        f" AND {table}.company = a.company AND {table}.customer = a.customer)"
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

    # Administrator retains native mutation authority for trusted services.
    # Reads still obey configured company/context and reference scope.
    if user == "Administrator" and action not in ("read", "select", "report"):
        return True
    reject_legacy_shares(doc.doctype, user)
    if not can("view_dashboard", user) or action not in ("read", "select", "report"):
        deny_access()


    if doc.doctype == ACCOUNT:

        account_name = doc.name

    elif doc.doctype == "Recovery Payment Allocation":

        commitment = frappe.db.get_value("Customer Payment Commitment", doc.commitment,
            ["recovery_account", "company", "customer"], as_dict=True)
        if not commitment or any(doc.get(field) != commitment[field]
                                 for field in ("company", "customer")):
            deny_access()
        account_name = commitment.recovery_account

    else:

        account_name = doc.recovery_account

    if not account_name:
        deny_access()
    account = account_read_binding(account_name, user)
    if not account or any(doc.get(field) != account[field]
                          for field in ("company", "customer")):
        deny_access()
    return True


def account_read_binding(account_name, user):
    """Current authorized account identity, without portfolio scans on direct reads."""
    if not isinstance(account_name, str) or not account_name:
        return None
    account = identity_fact(("account_binding", user, current_company(), account_name),
        lambda: frappe.db.get_value(ACCOUNT, account_name,
            ["company", "customer", "assigned_user"], as_dict=True))
    if not account:
        return None
    from payment_recovery.security.read_scope import ACCOUNT_SCOPE
    if ACCOUNT_SCOPE.get() is not None:
        # allowed_accounts already establishes the dashboard capability for this
        # user/company in the opted-in read execution. Native document_permission
        # still checks enabled capability on every source. Do not repeat that
        # identical lookup a second time for each of hundreds of source rows.
        allowed = account_name in allowed_accounts(user)
    else:
        if not can("view_dashboard", user):
            return None
        # Equivalent to _allowed_accounts_uncached, without any mutation memo.
        allowed = (account.company in permitted_companies(user)
            and (can("view_company_customers", user) or account.assigned_user == user)
            and frappe.has_permission("Customer", "read", doc=account.customer,
                                      user=user, ignore_share_permissions=True))
    return account if allowed else None


def settings_permission(
    doc, user=None, ptype=None,
    permission_type=None, **kwargs
):

    user = user or frappe.session.user

    from payment_recovery.configuration.access import legacy_access_allowed
    return legacy_access_allowed(doc, user)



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


def deny_access():
    frappe.throw("Recovery document scope access denied.", frappe.PermissionError)


def reject_legacy_shares(doctype, user):
    # Frappe ORs legacy shares around list conditions and retries direct read
    # authorization via shares. Raise rather than return False; retain evidence.
    from frappe.share import get_shared
    if user != "Administrator" and identity_fact(
            ("legacy_shares", user, current_company(), doctype),
            lambda: bool(get_shared(doctype, user, limit=1))):
        deny_access()
