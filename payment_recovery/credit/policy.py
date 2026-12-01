from payment_recovery.credit.exposure import (
    check_credit_access,
    calculate_metrics,
)

from payment_recovery.credit.profile import (
    get_credit_profile,
)

from payment_recovery.credit.temporary import (
    get_effective_policy,
)

from payment_recovery.credit.approval import (
    get_approved_policy,
)

from payment_recovery.credit.hold import (
    get_hold_status,
)


def get_unified_credit_profile(customer):

    check_credit_access()

    profile = get_credit_profile(customer)

    hold = get_hold_status(customer)

    eligible = (
        profile["classification"] == "Commercial"
        and not profile["customer_disabled"]
    )

    if eligible:

        policy = get_effective_policy(customer)

        permanent = get_approved_policy(customer)

        effective = policy[
            "effective_approved_limit"
        ]

        metrics = calculate_metrics(
            profile["total_credit_exposure"],
            effective or 0,
        )

    else:

        permanent = {
            "approved_credit_days": None,
        }

        policy = {
            "permanent_approved_limit": None,
            "permanent_approval": None,
            "temporary_additional_limit": 0,
            "temporary_approval": None,
            "temporary_expiry": None,
        }

        effective = None

        metrics = calculate_metrics(
            profile["total_credit_exposure"],
            0,
        )

    if not eligible:

        status = (
            "Excluded"
            if profile["classification"] == "Excluded"
            else "Disabled"
        )

    elif hold["credit_hold"]:

        status = "On Hold"

    else:

        status = metrics["credit_status"]

    available = (
        0
        if hold["credit_hold"] or not eligible
        else metrics["available_credit"]
    )

    warnings = list(
        profile.get("profile_warnings") or []
    )

    if eligible and effective is None:

        warnings.append(
            "No approved commercial credit policy."
        )

    if hold["credit_hold"]:

        warnings.append(
            "Customer credit facility is on hold."
        )

    if hold["review_due"]:

        warnings.append(
            "Credit hold review is due."
        )

    return {
        **profile,
        "native_credit_status":
            profile["credit_status"],
        "native_erpnext_limit":
            profile["effective_credit_limit"],
        "permanent_approved_limit":
            policy["permanent_approved_limit"],
        "permanent_approval":
            policy["permanent_approval"],
        "approved_credit_days":
            permanent["approved_credit_days"],
        "temporary_additional_limit":
            policy["temporary_additional_limit"],
        "temporary_approval":
            policy["temporary_approval"],
        "temporary_expiry":
            policy["temporary_expiry"],
        "effective_approved_limit":
            effective,
        "approved_policy_metrics":
            metrics,
        "credit_hold":
            hold["credit_hold"],
        "hold_details": hold,
        "policy_status": status,
        "policy_available_credit": available,
        "policy_warnings": warnings,
        "enforcement_mode": "Monitoring",
        "sales_blocking_enabled": False,
    }
