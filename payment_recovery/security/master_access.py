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


def recovery_contact_customers(user):
    """Only customers whose recovery accounts this restricted reader can read."""
    from payment_recovery.security.document_access import allowed_accounts
    accounts=allowed_accounts(user)
    if not accounts:return set()
    return set(frappe.get_all('Customer Recovery Account',filters={'name':['in',accounts]},pluck='customer'))


def contact_query(user=None):
    user=user or frappe.session.user
    if not restricted_reader(user):return ''
    from frappe.share import get_shared
    if get_shared('Contact',user,limit=1):
        frappe.throw('Recovery contact access is unavailable while legacy shares exist.',frappe.PermissionError)
    customers=recovery_contact_customers(user)
    companies=allowed_values('Company',user)
    if not customers or not companies:return '1=0'
    customer_values=','.join(frappe.db.escape(value) for value in customers)
    company_values=','.join(frappe.db.escape(value) for value in companies)
    # At least one scoped Customer link, and EVERY relationship must be scoped.
    # A contact shared with another customer or Supplier is not safe to disclose.
    return f'''EXISTS (SELECT 1 FROM `tabDynamic Link` pr_contact_link
        WHERE pr_contact_link.parent=`tabContact`.name AND pr_contact_link.parenttype='Contact'
        AND pr_contact_link.link_doctype='Customer' AND pr_contact_link.link_name IN ({customer_values}))
        AND NOT EXISTS (SELECT 1 FROM `tabDynamic Link` pr_other_link
        WHERE pr_other_link.parent=`tabContact`.name AND pr_other_link.parenttype='Contact'
        AND NOT ((pr_other_link.link_doctype='Customer' AND pr_other_link.link_name IN ({customer_values}))
            OR (pr_other_link.link_doctype='Company' AND pr_other_link.link_name IN ({company_values}))))'''


def contact_permission(doc,user=None,ptype=None,permission_type=None,**kwargs):
    user=user or frappe.session.user
    if not restricted_reader(user):return True
    action=ptype or permission_type or 'read'
    from frappe.share import get_shared
    if get_shared('Contact',user,limit=1):
        frappe.throw('Recovery contact access is unavailable while legacy shares exist.',frappe.PermissionError)
    customers=recovery_contact_customers(user)
    companies=allowed_values('Company',user)
    links=doc.get('links') or []
    if (action not in ('read','select') or not any(
            row.link_doctype=='Customer' and row.link_name in customers for row in links)
            or any(row.link_name not in (
                customers if row.link_doctype=='Customer' else companies if row.link_doctype=='Company' else set()
            ) for row in links)):
        # Frappe can fall back to legacy DocShare when hooks merely return False.
        frappe.throw('Recovery contact scope access denied.',frappe.PermissionError)
    return True
