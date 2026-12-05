import frappe

from payment_recovery.security.roles import MASTER_READER, RECOVERY_ROLES
from payment_recovery.security.master_access import restricted_reader


PROTECTED_DOCTYPES = frozenset({
    "Customer Recovery Account",
    "Payment Recovery Follow-up",
    "Customer Payment Commitment",
    "Recovery Payment Allocation",
    "Recurring Payment Agreement",
    "Recovery Payment Instruction",
    "Recovery Lifecycle Request",
    "Recovery Financial Review",
    "Recovery Assignment Log",
    "Credit Limit Request",
    "Temporary Credit Request",
    "Credit Hold Request",
    "Credit Risk Register",
    "Recovery Aging Health",
    "Payment Recovery Settings",
    "Recovery Company Settings",
})

MASTER_DOCTYPES = frozenset({
    "Company",
    "Customer",
})


def reject(message):

    frappe.throw(
        "Payment Recovery Security: " + message,
        frappe.PermissionError,
    )


def validate_share(doc, method=None):

    doctype = doc.share_doctype

    if doctype in PROTECTED_DOCTYPES:

        reject(
            "Recovery documents must be accessed through "
            "recovery roles and authorized account scope, "
            "not through document sharing."
        )

    if doctype not in MASTER_DOCTYPES:

        return

    if doc.everyone:

        reject(
            "Public Company and Customer sharing is prohibited."
        )

    if (
        doc.user
        and restricted_reader(doc.user)
    ):

        reject(
            "Company and Customer access for Master Reader "
            "users must be configured through User Permissions."
        )


def validate_reader_assignment(doc, method=None):

    roles = {
        row.role
        for row in doc.get("roles", [])
    }

    if MASTER_READER not in roles:

        return

    incompatible_roles = {
        "System Manager",
        "Accounts Manager",
        "Accounts User",
        "Stock User",
        "Stock Manager",
        "Sales User",
        "Sales Manager",
        "Sales Master Manager",
    }

    if roles.intersection(incompatible_roles):

        # Frappe's initial wizard gives a new owner every installed role. Keep
        # its native administrator roles without the dedicated staff reader.
        # Client document flags and later user edits cannot enter this path.
        if (frappe.flags.get("in_setup_wizard")
                and frappe.session.user == "Administrator"
                and doc.is_new()
                and not doc.get("role_profile_name")
                and not doc.get("role_profiles")
                and "System Manager" in roles
                and set(RECOVERY_ROLES).issubset(roles)
                and not frappe.is_setup_complete()):
            doc.set("roles", [row for row in doc.get("roles", [])
                              if row.role != MASTER_READER])
            return

        reject(
            "Master Reader is intended for dedicated recovery "
            "staff and must not be combined with broad ERPNext "
            "operational or administrative roles."
        )

    public_shares = frappe.db.exists(
        "DocShare",
        {
            "share_doctype": ["in", sorted(MASTER_DOCTYPES)],
            "everyone": 1,
        },
    )

    if public_shares:

        reject(
            "Resolve existing public master-data shares "
            "before assigning the Master Reader role."
        )

    if doc.name and frappe.db.exists(
        "DocShare",
        {
            "share_doctype": ["in", sorted(MASTER_DOCTYPES)],
            "user": doc.name,
        },
    ):

        reject(
            "Remove conflicting Company or Customer shares "
            "before assigning the Master Reader role."
        )


def audit_existing_shares():

    protected = frappe.get_all(
        "DocShare",
        filters={
            "share_doctype": [
                "in",
                sorted(PROTECTED_DOCTYPES),
            ],
        },
        pluck="name",
    )

    public_master = frappe.get_all(
        "DocShare",
        filters={
            "share_doctype": [
                "in",
                sorted(MASTER_DOCTYPES),
            ],
            "everyone": 1,
        },
        pluck="name",
    )

    readers = frappe.get_all(
        "Has Role",
        filters={
            "role": MASTER_READER,
            "parenttype": "User",
        },
        pluck="parent",
    )

    reader_shares = []

    if readers:

        reader_shares = frappe.get_all(
            "DocShare",
            filters={
                "share_doctype": [
                    "in",
                    sorted(MASTER_DOCTYPES),
                ],
                "user": ["in", readers],
            },
            pluck="name",
        )

    return {
        "protected_shares": protected,
        "public_master_shares": public_master,
        "reader_master_shares": reader_shares,
    }


def require_clean_sharing_state():

    result = audit_existing_shares()

    if any(result.values()):

        frappe.throw(
            "Payment Recovery Security: Existing conflicting "
            "document shares must be reviewed before deployment."
        )

    return result
