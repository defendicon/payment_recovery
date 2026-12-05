from collections import Counter

import frappe

from frappe.utils import now_datetime, today

from payment_recovery.security.policies import require

from payment_recovery.credit.exposure import (
    check_credit_access,
)

from payment_recovery.credit.alerts import (
    get_management_recipient,
)

from payment_recovery.credit.profile import (
    classify_customer,
)

from payment_recovery.credit.policy import (
    get_unified_credit_profile,
)

from payment_recovery.credit import (
    aging_assessment,
    aging_register,
    aging_risk,
    register,
)


def assessment_verified(data):

    required = (
        "detection_allowed",
        "resolution_allowed",
        "independent_coverage_verified",
        "ledger_consistent",
        "source_permissions_verified",
        "summary_consistent",
    )

    return all(
        data.get(field) is True
        for field in required
    )


def sync_scheduled_aging(dry_run=True):

    """
    Internal scheduler operation.

    Caller must hold register.LOCK_NAME through
    commit or rollback.

    Unverified assessments are preview-only.
    No accounting writes.
    No session privilege elevation.
    No public RPC exposure.
    """

    if type(dry_run) is not bool:

        frappe.throw("Invalid dry-run option.")

    settings = check_credit_access()

    require("manage_automation")

    recipient = get_management_recipient(settings)

    if frappe.session.user != recipient:

        frappe.throw(
            "Scheduled aging requires the designated "
            "automation user.",
            frappe.PermissionError,
        )

    if not frappe.has_permission(
        register.REGISTER, "read"
    ):

        frappe.throw(
            "Risk Register access denied.",
            frappe.PermissionError,
        )

    config = aging_risk.get_config(settings)

    if (
        not settings.enable_credit_automation
        or not settings.enable_credit_risk_register
        or not config["enabled"]
    ):

        return {
            "status": "DISABLED",
            "actions": [],
            "applied_actions": 0,
        }

    from payment_recovery.credit import aging_health
    if not frappe.db.table_exists(aging_health.DT):
        # Source can load before the selected migration (for example a naturally
        # recycled worker). Never apply risks without durable health capability.
        return {'status': 'SCHEMA_NOT_READY', 'actions': [], 'applied_actions': 0,
                'company': settings.company}

    company = settings.company

    currency = frappe.db.get_value(
        "Company",
        company,
        "default_currency",
    )

    customers = frappe.get_list(
        "Customer",
        fields=["name", "customer_name"],
        order_by="name asc",
        limit_page_length=0,
    )

    detected = []

    verified = set()

    excluded = []

    errors = []

    statuses = Counter()

    health_states = {}

    assessed = 0

    for row in customers:

        customer = row.name

        try:

            classification = classify_customer(
                customer, settings
            )

            if (
                classification["classification"]
                != "Commercial"
                or classification["disabled"]
            ):

                excluded.append(customer)
                health_states[customer] = ('EXCLUDED', None)

                continue

            data = aging_assessment.assess_customer(
                customer
            )

            if (
                data["company"] != company
                or data["customer"] != customer
                or data["currency"] != currency
                or data["report_date"] != today()
            ):

                frappe.throw(
                    "Scheduled aging scope mismatch."
                )

            if (
                data["detection_allowed"]
                and data["risks"]
            ):

                profile = get_unified_credit_profile(
                    customer
                )

                if (
                    profile["classification"]
                    != "Commercial"
                    or profile["customer_disabled"]
                ):

                    frappe.throw(
                        "Customer eligibility changed."
                    )

                detected.append({
                    "customer": customer,
                    "customer_name": row.customer_name,
                    "total_credit_exposure":
                        profile["total_credit_exposure"],
                    "effective_approved_limit":
                        profile.get(
                            "effective_approved_limit"
                        ),
                    "assigned_user":
                        profile.get("assigned_user"),
                    "risks": data["risks"],
                })

            if assessment_verified(data):

                verified.add(customer)
                health_states[customer] = ('VERIFIED', None)
            else:
                health_states[customer] = ('REVIEW', None)

            statuses[
                data["assessment_status"]
            ] += 1

            assessed += 1

        except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
            # The transaction owner must restart; savepoints may be gone.
            raise

        except Exception as exc:

            health_states[customer] = ('FAILED', type(exc).__name__)
            errors.append({
                "customer": customer,
                "error_type": type(exc).__name__,
            })

    overview = {
        "company": company,
        "currency": currency,
        "customers": detected,
    }

    proposed = register.build_risk_records(
        overview
    )

    # Only independently verified assessments
    # may enter the persistent risk lifecycle.

    eligible = {
        key: value
        for key, value in proposed.items()
        if value["customer"] in verified
    }

    existing = frappe.get_list(
        register.REGISTER,
        filters={
            "company": company,
            "risk_code": [
                "in",
                sorted(aging_register.AGING_CODES)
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

    preview_actions = (
        aging_register.plan_aging_changes(
            proposed,
            existing,
            verified,
            verified,
            config,
        )
    )

    guarded_actions = (
        aging_register.plan_aging_changes(
            eligible,
            existing,
            verified,
            verified,
            config,
        )
    )

    applied = 0

    timestamp = now_datetime()

    for action in guarded_actions:

        if action["action"] == "REVIEW":

            continue

        if not dry_run:

            register.apply_action(
                action, timestamp
            )

            applied += 1

    if not dry_run:
        from payment_recovery.credit import aging_health
        for customer, (state, error_type) in health_states.items():
            aging_health.record(company, customer, state, timestamp, error_type=error_type)
        aging_health.record(company, None, 'COMPLETED', timestamp)

    return {
        "status": (
            "WAITING_FOR_COVERAGE"
            if assessed != len(verified) or errors
            else "SUCCESS"
        ),
        "mode": "PREVIEW" if dry_run else "APPLY",
        "company": company,
        "visible_customers": len(customers),
        "assessed_customers": assessed,
        "excluded_customers": len(excluded),
        "verified_customers": len(verified),
        "assessment_statuses": dict(statuses),
        "proposed_conditions": len(proposed),
        "eligible_conditions": len(eligible),
        "blocked_conditions":
            len(proposed) - len(eligible),
        "risk_counts": dict(Counter(
            row["risk_code"]
            for row in proposed.values()
        )),
        "preview_actions": dict(Counter(
            row["action"]
            for row in preview_actions
        )),
        "guarded_actions": dict(Counter(
            row["action"]
            for row in guarded_actions
        )),
        "applied_actions": applied,
        "errors": errors,
        "notifications_sent": 0,
        "sales_blocking_enabled": False,
    }
