"""Establish verified assignment history without backdating."""

import frappe

from payment_recovery.assignment_log import insert_assignment_log

from payment_recovery.recovery import get_settings

from payment_recovery.forecasting.access import (
    require_full_company,
)

from payment_recovery.forecasting.engine import (
    permitted_accounts,
)

BASELINE_REASON = (
    "Phase 5 verified assignment baseline; "
    "not evidence of earlier historical assignments."
)


def establish_assignment_baseline(dry_run=True):

    if type(dry_run) is not bool:
        frappe.throw("Invalid baseline dry-run option.")

    settings = get_settings()

    require_full_company(settings)

    accounts = permitted_accounts(settings)

    details = []
    created = 0

    for account in sorted(accounts, key=lambda row: row.name):

        if not dry_run:

            locked = frappe.db.sql(
                """
                SELECT name, company, customer, assigned_user
                FROM `tabCustomer Recovery Account`
                WHERE name = %s
                FOR UPDATE
                """,
                (account.name,),
                as_dict=True,
            )

            if not locked:
                frappe.throw("Recovery account not found.")

            current = locked[0]

            if (
                current.company != settings.company
                or current.customer != account.customer
            ):
                frappe.throw("Recovery account scope changed.")

            officer = current.assigned_user

            existing = frappe.db.sql(
                """
                SELECT name
                FROM `tabRecovery Assignment Log`
                WHERE recovery_account = %s
                LIMIT 1 FOR UPDATE
                """,
                (account.name,),
            )

        else:

            officer = account.assigned_user

            existing = frappe.db.exists(
                "Recovery Assignment Log",
                {"recovery_account": account.name},
            )

        if existing:
            status = "HISTORY_EXISTS"

        elif not officer:
            status = "UNASSIGNED"

        else:

            status = "PREVIEW" if dry_run else "CREATED"

            if not dry_run:

                insert_assignment_log({
                    "recovery_account": account.name,
                    "company": settings.company,
                    "customer": account.customer,
                    "previous_officer": officer,
                    "new_officer": officer,
                    "reason": BASELINE_REASON,
                    "commitments_updated": 0,
                })

                created += 1

        details.append({
            "customer": account.customer,
            "officer": officer,
            "status": status,
        })

    return {
        "status": "PREVIEW" if dry_run else "SUCCESS",
        "accounts": len(accounts),
        "eligible": sum(
            row["status"] in ("PREVIEW", "CREATED")
            for row in details
        ),
        "created": created,
        "details": details,
        "accounting_writes": 0,
    }
