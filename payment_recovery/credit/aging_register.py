from collections import Counter

import frappe

from frappe.utils import now_datetime

from payment_recovery.security.policies import require

from payment_recovery.credit.exposure import (
    check_credit_access,
)

from payment_recovery.credit.profile import (
    classify_customer,
)

from payment_recovery.credit.policy import (
    get_unified_credit_profile,
)

from payment_recovery.credit import aging_risk

from payment_recovery.customer360 import aging

from payment_recovery.credit.register import (
    REGISTER,
    LOCK_NAME,
    build_risk_records,
    apply_action,
)


AGING_CODES = aging_risk.AGING_RISK_CODES

MISMATCH_CODE = "AGING_RECONCILIATION_MISMATCH"

ZERO_NET_CODE = "ZERO_NET_OPEN_VOUCHERS"


def collect_assessments(settings, config):

    customers = frappe.get_list(
        "Customer",
        fields=["name", "customer_name"],
        order_by="name asc",
        limit_page_length=0,
    )

    currency = frappe.db.get_value(
        "Company",
        settings.company,
        "default_currency",
    )

    observed = set()

    reconciliation_verified = set()

    excluded = []

    errors = []

    detected = []

    for row in customers:

        customer = row.name

        try:

            classification = classify_customer(
                customer,
                settings,
            )

            if (
                classification["classification"]
                != "Commercial"
                or classification["disabled"]
            ):

                excluded.append(customer)

                continue

            # Never elevate the session user.
            # Full accounting reconciliation is
            # available only to Administrator.

            if frappe.session.user == "Administrator":

                data = aging.get_aging_reconciliation(
                    customer,
                    basis="Due Date",
                    payment_terms=0,
                )

                reconciliation = data["reconciliation"]

            else:

                data = aging.get_aging_summary(
                    customer,
                    basis="Due Date",
                    payment_terms=0,
                )

                reconciliation = None

            if (
                data["company"] != settings.company
                or data["customer"] != customer
                or data["currency"] != currency
            ):

                frappe.throw(
                    "Aging assessment scope mismatch."
                )

            profile = get_unified_credit_profile(
                customer
            )

            risks = aging_risk.evaluate_aging_risks(
                data["summary"],
                config,
                reconciliation=reconciliation,
                classification=classification[
                    "classification"
                ],
                disabled=classification["disabled"],
            )

            detected.append({
                "customer": customer,
                "customer_name": row.customer_name,
                "total_credit_exposure":
                    profile["total_credit_exposure"],
                "effective_approved_limit":
                    profile.get("effective_approved_limit"),
                "assigned_user":
                    profile.get("assigned_user"),
                "risks": risks,
            })

            if (
                reconciliation is not None
                and reconciliation.get("reconciled") is True
            ):

                reconciliation_verified.add(customer)

                observed.add(customer)

            elif reconciliation is None:

                # Without independent accounting
                # reconciliation, positive detections
                # are provisional. Do not auto-resolve.

                pass

        except Exception as exc:

            errors.append({
                "customer": customer,
                "error_type": type(exc).__name__,
                "error": str(exc),
            })

    return {
        "company": settings.company,
        "currency": currency,
        "customers": detected,
        "observed_customers": observed,
        "reconciliation_verified":
            reconciliation_verified,
        "excluded_customers": excluded,
        "errors": errors,
        "visible_customers": len(customers),
    }


def plan_aging_changes(
    current,
    existing,
    observed_customers,
    reconciliation_verified,
    config,
):

    observed = set(observed_customers)

    verified = set(reconciliation_verified)

    existing_map = {}

    for row in existing:

        if row["risk_code"] not in AGING_CODES:

            continue

        key = row["risk_key"]

        if key in existing_map:

            frappe.throw(
                "Duplicate aging risk identity."
            )

        existing_map[key] = row

    actions = []

    for key, values in current.items():

        if values["risk_code"] not in AGING_CODES:

            frappe.throw(
                "Unexpected non-aging risk condition."
            )

        old = existing_map.get(key)

        if old is None:

            action = "CREATE"

        elif old["risk_status"] == "Resolved":

            action = "REOPEN"

        elif old["risk_status"] == "Open":

            action = "UPDATE"

        else:

            frappe.throw(
                "Invalid stored aging risk status."
            )

        actions.append({
            "action": action,
            "name": old["name"] if old else None,
            "risk_key": key,
            "customer": values["customer"],
            "risk_code": values["risk_code"],
            "values": values,
        })

    for key, old in existing_map.items():

        if key in current:

            continue

        if old["risk_status"] != "Open":

            continue

        customer = old["customer"]

        code = old["risk_code"]

        can_resolve = (
            customer in observed
            and customer in verified
        )

        if code == MISMATCH_CODE:

            can_resolve = (
                can_resolve
                and config["detect_mismatch"]
            )

        elif code == ZERO_NET_CODE:

            can_resolve = (
                can_resolve
                and config["detect_zero_net"]
            )

        actions.append({
            "action": (
                "RESOLVE"
                if can_resolve
                else "REVIEW"
            ),
            "name": old["name"],
            "risk_key": key,
            "customer": customer,
            "risk_code": code,
            "values": None,
        })

    return actions


def sync_aging_risks(
    dry_run=True,
    preview_disabled=False,
):

    """
    Internal administrative operation.

    Caller must hold the existing credit register
    lock across apply and commit or rollback.

    Preview never applies changes.

    This function never commits.
    """

    if (
        type(dry_run) is not bool
        or type(preview_disabled) is not bool
    ):

        frappe.throw("Invalid synchronization option.")

    settings = check_credit_access()

    require("manage_automation")

    config = aging_risk.get_config(settings)

    if preview_disabled and not dry_run:

        frappe.throw(
            "Disabled feature override is preview-only."
        )

    if (
        not config["enabled"]
        and not preview_disabled
    ):

        return {
            "status": "DISABLED",
            "actions": [],
        }

    # Initial implementation requires verified
    # reconciliation for persistent aging records.

    if (
        not dry_run
        and frappe.session.user != "Administrator"
    ):

        frappe.throw(
            "Verified aging synchronization currently "
            "requires Administrator.",
            frappe.PermissionError,
        )

    overview = collect_assessments(
        settings,
        config,
    )

    current = build_risk_records(
        overview
    )

    existing = frappe.get_list(
        REGISTER,
        filters={
            "company": settings.company,
            "risk_code": [
                "in", sorted(AGING_CODES)
            ],
        },
        fields=[
            "name",
            "risk_key",
            "risk_status",
            "customer",
            "risk_code",
        ],
        limit_page_length=0,
    )

    actions = plan_aging_changes(
        current,
        existing,
        overview["observed_customers"],
        overview["reconciliation_verified"],
        config,
    )

    summary = {
        "visible_customers":
            overview["visible_customers"],
        "assessed_customers":
            len(overview["customers"]),
        "reconciliation_verified":
            len(overview["reconciliation_verified"]),
        "excluded_customers":
            len(overview["excluded_customers"]),
        "calculation_errors":
            len(overview["errors"]),
        "detected_conditions": len(current),
        "existing_aging_records": len(existing),
        "create": 0,
        "update": 0,
        "reopen": 0,
        "resolve": 0,
        "review": 0,
    }

    timestamp = now_datetime()

    for action in actions:

        summary[
            action["action"].lower()
        ] += 1

        if not dry_run:

            apply_action(
                action,
                timestamp,
            )

    return {
        "status": "SUCCESS",
        "mode": "PREVIEW" if dry_run else "APPLY",
        "company": settings.company,
        "aging_enabled": config["enabled"],
        "summary": summary,
        "risk_counts": dict(Counter(
            value["risk_code"]
            for value in current.values()
        )),
        "errors": overview["errors"],
        "actions": actions,
        "notifications_sent": 0,
        "sales_blocking_enabled": False,
    }
