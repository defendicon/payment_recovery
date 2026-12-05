import hashlib
import json

from payment_recovery.configuration.scope import company_endpoint
import frappe

from payment_recovery.assignment_log import insert_assignment_log

from payment_recovery.recovery import get_settings

from payment_recovery.security.policies import (
    can,
    require,
    require_account,
    can_access_company,
)

ACCOUNT = "Customer Recovery Account"
COMMITMENT = "Customer Payment Commitment"
LOG = "Recovery Assignment Log"

ACTIVE_COMMITMENTS = [
    "Upcoming",
    "Due Today",
    "Partially Paid",
    "Broken Promise",
    "Partially Paid - Overdue",
]



# Assignment Concurrency Protection

def assignment_version(account, commitments):

    payload = {
        "account": account.name,
        "company": account.company,
        "customer": account.customer,
        "assigned_user": account.assigned_user or "",
        "modified": str(account.modified or ""),
        "commitments": sorted(commitments),
    }

    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(
        encoded
    ).hexdigest()


def check_access():

    require("assign_customers")

    settings = get_settings()

    if not can_access_company(settings.company):

        frappe.throw(
            "Company access denied.",
            frappe.PermissionError,
        )

    return settings


def validate_officer(user, company, customer=None):

    if not isinstance(user, str) or not user:

        frappe.throw(
            "Select a recovery officer."
        )

    if user in ("Guest", "Administrator"):

        frappe.throw(
            "Select an enabled named recovery user."
        )

    details = frappe.db.get_value(
        "User",
        user,
        ["enabled", "user_type"],
        as_dict=True,
    )

    if (
        not details
        or not details.enabled
        or details.user_type != "System User"
    ):

        frappe.throw(
            "Recovery officer must be an enabled System User."
        )

    if not can("record_followup", user):

        frappe.throw(
            "Selected user has no recovery operation permission."
        )

    if not frappe.has_permission(
        "Company",
        "read",
        doc=company,
        user=user,
    ):

        frappe.throw(
            "Selected officer has no Company access."
        )

    if customer and not frappe.has_permission(
        "Customer",
        "read",
        doc=customer,
        user=user,
    ):

        frappe.throw(
            "Selected officer has no access to this Customer."
        )

    if not frappe.has_permission(
        ACCOUNT, "read", user=user
    ):

        frappe.throw(
            "Selected officer has no Recovery Account access."
        )


@frappe.whitelist()
@company_endpoint()
def get_assignment_data(company=None):

    settings = check_access()

    accounts = frappe.get_list(
        ACCOUNT,
        filters={
            "company": settings.company,
            "recovery_status": ["in", [
                "Active", "On Hold"
            ]],
        },
        fields=[
            "name",
            "customer",
            "customer_name",
            "assigned_user",
            "outstanding_balance",
            "priority",
            "recovery_status",
        ],
        order_by="outstanding_balance desc",
        limit_page_length=0,
    )

    officers = []

    candidates = frappe.get_all(
        "User",
        filters={
            "enabled": 1,
            "user_type": "System User",
            "name": ["not in", [
                "Guest", "Administrator"
            ]],
        },
        fields=["name", "full_name"],
        limit_page_length=0,
    )

    for user in candidates:

        if not can(
            "record_followup", user.name
        ):
            continue

        if not frappe.has_permission(
            "Company",
            "read",
            doc=settings.company,
            user=user.name,
        ):
            continue

        if not frappe.has_permission(
            ACCOUNT,
            "read",
            user=user.name,
        ):
            continue

        officers.append(user)

    return {
        "company": settings.company,
        "currency": frappe.db.get_value(
            "Company",
            settings.company,
            "default_currency"
        ),
        "accounts": accounts,
        "officers": officers,
    }


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def assign_customers(
    recovery_accounts,
    new_officer,
    reason,
    dry_run=True,
    expected_versions=None,
    company=None,
):

    settings = check_access()

    if isinstance(recovery_accounts, str):

        recovery_accounts = frappe.parse_json(
            recovery_accounts
        )

    if dry_run in (True, 1, "1", "true", "True"):
        preview = True

    elif dry_run in (
        False, 0, "0", "false", "False"
    ):
        preview = False

    else:
        frappe.throw("Invalid dry-run option.")

    if (
        not isinstance(recovery_accounts, list)
        or not recovery_accounts
        or len(recovery_accounts) > 100
        or any(
            not isinstance(name, str)
            or not name.strip()
            for name in recovery_accounts
        )
    ):

        frappe.throw(
            "Select between 1 and 100 recovery accounts."
        )

    names = sorted(set(recovery_accounts))

    if not preview:

        if isinstance(expected_versions, str):

            expected_versions = frappe.parse_json(
                expected_versions
            )

        if not isinstance(expected_versions, dict):

            frappe.throw(
                "Assignment preview is required "
                "before confirmation."
            )

        if set(expected_versions) != set(names):

            frappe.throw(
                "Assignment selection has changed. "
                "Generate a new preview."
            )

        if any(
            not isinstance(value, str)
            or len(value) != 64
            for value in expected_versions.values()
        ):

            frappe.throw(
                "Invalid assignment preview version."
            )

    if not isinstance(reason, str):

        frappe.throw("Assignment reason is required.")

    reason = reason.strip()

    if not reason or len(reason) > 1000:

        frappe.throw(
            "Enter an assignment reason of up to 1000 characters."
        )

    validate_officer(
        new_officer,
        settings.company,
    )

    details = []

    savepoint = "recovery_assignment"

    if not preview:
        frappe.db.savepoint(savepoint)

    try:

        # Validate the entire batch before writing.

        for name in names:

            if not preview:

                locked = frappe.db.sql(
                    """
                    SELECT name
                    FROM `tabCustomer Recovery Account`
                    WHERE name = %s
                    FOR UPDATE
                    """,
                    (name,),
                )

                if not locked:

                    frappe.throw(
                        "Recovery account not found."
                    )

            account = frappe.get_doc(
                ACCOUNT, name
            )

            require_account(
                account, "assign_customers"
            )

            account.check_permission("read")

            if account.company != settings.company:

                frappe.throw(
                    "Recovery company mismatch."
                )

            if account.recovery_status not in (
                "Active", "On Hold"
            ):

                frappe.throw(
                    "Only active or on-hold accounts "
                    "can be assigned."
                )

            validate_officer(
                new_officer,
                account.company,
                account.customer,
            )

            commitments = frappe.get_all(
                COMMITMENT,
                filters={
                    "recovery_account": name,
                    "company": account.company,
                    "customer": account.customer,
                    "commitment_status": [
                        "in",
                        ACTIVE_COMMITMENTS
                    ],
                },
                pluck="name",
                limit_page_length=0,
            )

            version = assignment_version(
                account, commitments
            )

            if not preview:

                if expected_versions.get(name) != version:

                    frappe.throw(
                        "Customer assignment or recovery "
                        "record changed after preview. "
                        "Refresh and generate a new preview."
                    )

            details.append({
                "version": version,
                "recovery_account": name,
                "customer": account.customer,
                "customer_name":
                    account.customer_name,
                "previous_officer":
                    account.assigned_user,
                "new_officer": new_officer,
                "action": (
                    "UNCHANGED"
                    if account.assigned_user
                        == new_officer
                    else "ASSIGN"
                ),
                "commitments": commitments,
            })

        if not preview:

            for row in details:

                if row["action"] == "UNCHANGED":
                    continue

                account = frappe.get_doc(
                    ACCOUNT,
                    row["recovery_account"],
                )

                account.assigned_user = new_officer

                account.save(
                    ignore_permissions=True
                )

                for name in row["commitments"]:

                    commitment = frappe.get_doc(
                        COMMITMENT, name
                    )

                    commitment.assigned_user = (
                        new_officer
                    )

                    commitment.save(
                        ignore_permissions=True
                    )

                insert_assignment_log({
                    "recovery_account": account.name,
                    "company": account.company,
                    "customer": account.customer,
                    "previous_officer":
                        row["previous_officer"],
                    "new_officer": new_officer,
                    "reason": reason,
                    "commitments_updated":
                        len(row["commitments"]),
                })

    except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
        # InnoDB may already have rolled back the full transaction, including
        # this savepoint. Preserve the conflict so the request/job owner can
        # restart the entire unit instead of masking it with error 1305.
        raise

    except Exception:

        if not preview:

            frappe.db.rollback(
                save_point=savepoint
            )

        raise

    return {
        "mode": "PREVIEW" if preview else "APPLY",
        "selected": len(details),
        "versions": {
            row["recovery_account"]: row["version"]
            for row in details
        },
        "assignments": sum(
            row["action"] == "ASSIGN"
            for row in details
        ),
        "unchanged": sum(
            row["action"] == "UNCHANGED"
            for row in details
        ),
        "details": details,
    }
