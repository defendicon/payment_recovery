import hashlib
import json

import frappe

from frappe.utils import (
    flt,
    cint,
    now_datetime,
)

from payment_recovery.security.policies import require

from payment_recovery.credit.exposure import (
    check_credit_access,
)

from payment_recovery.credit.risk import (
    get_risk_overview,
    SEVERITY_RANK,
)


REGISTER = "Credit Risk Register"

LOCK_NAME = "payment_recovery_credit_risk_sync"

# Only resolve risks whose absence can be determined
# conservatively from an observed customer profile.
#
# Permission-filtered Sales Orders, potentially stale
# commitments and missing reconciliation information
# require additional verification before closure.

AUTO_RESOLVE_CODES = {
    "POLICY_MISSING",
    "CREDIT_LIMIT_EXCEEDED",
    "CREDIT_LIMIT_REACHED",
    "NEAR_CREDIT_LIMIT",
    "ACTIVE_CREDIT_HOLD",
    "HOLD_REVIEW_DUE",
    "PAYMENT_TERMS_MISSING",
}


def make_risk_key(company, customer, risk_code):

    payload = json.dumps(
        [company, customer, risk_code],
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


def build_risk_records(overview):

    company = overview["company"]

    records = {}

    for customer in overview["customers"]:

        for risk in customer["risks"]:

            code = risk["code"]

            key = make_risk_key(
                company,
                customer["customer"],
                code,
            )

            if key in records:

                frappe.throw(
                    "Duplicate detected risk identity."
                )

            records[key] = {
                "risk_key": key,
                "company": company,
                "customer": customer["customer"],
                "customer_name":
                    customer["customer_name"],
                "currency": overview["currency"],
                "assigned_user":
                    customer.get("assigned_user"),
                "risk_code": code,
                "severity": risk["severity"],
                "risk_message": risk["message"],
                "credit_exposure": flt(
                    customer["total_credit_exposure"],
                    2,
                ),
                "effective_approved_limit": flt(
                    customer.get(
                        "effective_approved_limit"
                    ),
                    2,
                ),
                "has_approved_limit": int(
                    customer.get(
                        "effective_approved_limit"
                    ) is not None
                ),
                "risk_amount": flt(
                    risk.get("amount"), 2
                ),
                "risk_amount_available": int(
                    risk.get("amount") is not None
                ),
            }

    return records


def plan_changes(
    current,
    existing,
    observed_customers,
):

    observed_customers = set(
        observed_customers
    )

    existing_map = {}

    for row in existing:

        key = row["risk_key"]

        if key in existing_map:

            frappe.throw(
                "Duplicate stored risk identity."
            )

        existing_map[key] = row

    actions = []

    for key, values in current.items():

        old = existing_map.get(key)

        if old is None:

            action = "CREATE"

        elif old["risk_status"] == "Resolved":

            action = "REOPEN"

        elif old["risk_status"] == "Open":

            action = "UPDATE"

        else:

            frappe.throw(
                "Invalid stored risk status."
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

        if (
            old["customer"] in observed_customers
            and old["risk_code"] in AUTO_RESOLVE_CODES
        ):

            action = "RESOLVE"

        else:

            action = "REVIEW"

        actions.append({
            "action": action,
            "name": old["name"],
            "risk_key": key,
            "customer": old["customer"],
            "risk_code": old["risk_code"],
            "values": None,
        })

    return actions


def apply_action(item, timestamp):

    action = item["action"]

    if action == "REVIEW":

        return

    if action == "CREATE":

        doc = frappe.get_doc({
            "doctype": REGISTER,
            **item["values"],
            "risk_status": "Open",
            "first_detected_on": timestamp,
            "last_detected_on": timestamp,
            "occurrence_count": 1,
        })

        doc.insert(ignore_permissions=True)

        return

    doc = frappe.get_doc(
        REGISTER, item["name"]
    )

    if doc.risk_key != item["risk_key"]:

        frappe.throw(
            "Risk record identity changed."
        )

    if action in ("UPDATE", "REOPEN"):

        previous_count = cint(
            doc.occurrence_count
        )

        doc.update(item["values"])

        doc.risk_status = "Open"

        doc.last_detected_on = timestamp

        if action == "REOPEN":

            doc.last_reopened_on = timestamp

            doc.occurrence_count = (
                max(previous_count, 1) + 1
            )

    elif action == "RESOLVE":

        doc.risk_status = "Resolved"

        doc.resolved_on = timestamp

        doc.resolution_reason = (
            "Risk condition no longer detected "
            "in the latest eligible assessment."
        )

    else:

        frappe.throw(
            "Invalid risk synchronization action."
        )

    doc.save(ignore_permissions=True)


def sync_risk_register(dry_run=True):

    """
    Internal administrative operation.

    The caller must hold LOCK_NAME across apply
    and transaction commit or rollback.

    This function never commits the transaction.
    """

    if type(dry_run) is not bool:

        frappe.throw("Invalid dry-run option.")

    settings = check_credit_access()

    require("manage_automation")

    overview = get_risk_overview()

    current = build_risk_records(
        overview
    )

    existing = frappe.get_list(
        REGISTER,
        filters={
            "company": settings.company,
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

    # Disabled or unavailable customers must not
    # be interpreted as financially resolved.

    observed = [
        row["customer"]
        for row in overview["customers"]
        if frappe.db.exists("Customer", row["customer"])
        and not frappe.db.get_value(
            "Customer", row["customer"], "disabled"
        )
    ]

    actions = plan_changes(
        current,
        existing,
        observed,
    )

    summary = {
        "detected_conditions": len(current),
        "existing_records": len(existing),
        "create": 0,
        "update": 0,
        "reopen": 0,
        "resolve": 0,
        "review": 0,
    }

    timestamp = now_datetime()

    for item in actions:

        summary[
            item["action"].lower()
        ] += 1

        if not dry_run:

            apply_action(
                item, timestamp
            )

    return {
        "mode": (
            "PREVIEW" if dry_run else "APPLY"
        ),
        "company": settings.company,
        "summary": summary,
        "risk_summary": overview["summary"],
        "risk_counts": overview["risk_counts"],
        "actions": [
            {
                "action": item["action"],
                "customer": item["customer"],
                "risk_code": item["risk_code"],
                "risk_key": item["risk_key"],
            }
            for item in actions
        ],
        "notifications_sent": 0,
        "sales_blocking_enabled": False,
    }
