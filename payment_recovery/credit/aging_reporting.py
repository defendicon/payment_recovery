from collections import Counter
from copy import deepcopy

from payment_recovery.configuration.scope import company_endpoint
import frappe

from frappe.utils import (
    flt,
    now_datetime,
    get_datetime,
)

from payment_recovery.credit import (
    aging_risk,
    risk_api,
)

from payment_recovery.credit.profile import (
    classify_customer,
)


OVERDUE_CODES = frozenset({
    "OVERDUE_RECEIVABLES",
    "AGING_30_PLUS",
    "AGING_60_PLUS",
    "AGING_90_PLUS",
})

ACCOUNTING_CODES = frozenset({
    "UNALLOCATED_CREDIT",
    "ZERO_NET_OPEN_VOUCHERS",
    "AGING_RECONCILIATION_MISMATCH",
})

AGING_CODES = aging_risk.AGING_RISK_CODES


# PR AGING FRESHNESS V1

FRESHNESS_MINUTES = 45


def is_fresh_record(row, as_of=None):

    detected = row.get("last_detected_on")

    if not detected:

        return False

    try:

        current = get_datetime(
            as_of or now_datetime()
        )

        detected = get_datetime(detected)

        elapsed = (
            current - detected
        ).total_seconds()

        return (
            0 <= elapsed
            <= FRESHNESS_MINUTES * 60
        )

    except (
        TypeError,
        ValueError,
        OverflowError,
    ):

        return False


def summarize_freshness(rows, as_of=None):

    current = as_of or now_datetime()

    active = [
        row for row in rows
        if row["risk_status"] == "Open"
        and row["risk_code"] in AGING_CODES
    ]

    stale = [
        row for row in active
        if not is_fresh_record(row, current)
    ]

    return {
        "freshness_minutes": FRESHNESS_MINUTES,
        "fresh_conditions": len(active) - len(stale),
        "stale_conditions": len(stale),
        "stale_customers": len({
            row["customer"]
            for row in stale
        }),
        "freshness_status": (
            "NO_OPEN_RECORDS"
            if not active
            else "STALE_RECORDS_PRESENT"
            if stale
            else "RECENT_DETECTION"
        ),
    }


def summarize_aging_records(rows):

    active = [
        row for row in rows
        if row["risk_status"] == "Open"
        and row["risk_code"] in AGING_CODES
    ]

    from payment_recovery.credit.aging_health import annotate
    active = annotate(active)
    current = now_datetime()
    freshness = summarize_freshness(active, current)
    stored_count = len(active)
    # Historical risk evidence remains visible in the register. Current KPI
    # amounts/counts must not imply stale observations are current exposure.
    unverified = sum(row.get('assessment_health') != 'VERIFIED' for row in active)
    active = [row for row in active if is_fresh_record(row, current)
              and row.get('assessment_health') == 'VERIFIED']

    counts = Counter(
        row["risk_code"]
        for row in active
    )

    overdue = {}

    credits = {}

    zero_net = set()

    mismatches = set()

    review_customers = set()

    for row in active:

        customer = row["customer"]

        code = row["risk_code"]

        amount = max(
            flt(row.get("risk_amount")),
            0,
        )

        if code in OVERDUE_CODES:

            # Avoid double counting overlapping
            # aging tiers for the same customer.

            overdue[customer] = max(
                overdue.get(customer, 0),
                amount,
            )

        elif code == "UNALLOCATED_CREDIT":

            credits[customer] = max(
                credits.get(customer, 0),
                amount,
            )

        elif code == "ZERO_NET_OPEN_VOUCHERS":

            zero_net.add(customer)

        elif code == "AGING_RECONCILIATION_MISMATCH":

            mismatches.add(customer)

        if code in ACCOUNTING_CODES:

            review_customers.add(customer)

    return {
        **freshness,
        "stored_open_conditions": stored_count,
        "unverified_conditions": unverified,
        "amount_scope": "Verified recent detected conditions only",
        "open_conditions": len(active),
        "customers_at_risk": len({
            row["customer"]
            for row in active
        }),
        "overdue_customers": len(overdue),
        "collectible_overdue": flt(
            sum(overdue.values()), 2
        ),
        "unallocated_credit_customers":
            len(credits),
        "unallocated_credit_amount": flt(
            sum(credits.values()), 2
        ),
        "zero_net_customers": len(zero_net),
        "accounting_mismatch_customers":
            len(mismatches),
        "accounting_review_customers":
            len(review_customers),
        "severity_counts": dict(Counter(
            row["severity"]
            for row in active
        )),
        "risk_counts": dict(counts),
        "latest_detection": max(
            (
                row["last_detected_on"]
                for row in active
                if row.get("last_detected_on")
            ),
            default=None,
        ),
    }


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_aging_risk_summary(company=None):

    settings = risk_api.check_risk_access()

    rows = risk_api.get_visible_records(
        settings,
        status="Open",
    )

    config = aging_risk.get_config(settings)

    return {
        "company": settings.company,
        "currency": frappe.db.get_value(
            "Company",
            settings.company,
            "default_currency",
        ),
        "source": "Persistent Risk Register",
        "calculated_on": now_datetime(),
        "aging_enabled": bool(
            config["enabled"]
        ),
        "automation_enabled": bool(
            config["enabled"]
            and settings.enable_credit_automation
            and settings.enable_credit_risk_register
        ),
        "summary": summarize_aging_records(rows),
        "sales_blocking_enabled": False,
    }


def merge_alert_overview(overview):

    """
    Merge persisted aging risks into live credit
    monitoring for management alerts only.

    Do not feed this merged result into the
    original Credit Risk Register lifecycle.
    """

    settings = risk_api.check_risk_access()

    config = aging_risk.get_config(settings)

    if (
        overview["company"] != settings.company
    ):

        frappe.throw(
            "Aging alert company mismatch.",
            frappe.PermissionError,
        )

    merged = deepcopy(overview)

    if not config["enabled"]:

        return merged

    from payment_recovery.credit.aging_health import annotate
    rows = annotate([row for row in risk_api.get_visible_records(settings, status="Open")
                     if row['risk_code'] in AGING_CODES])

    customers = {
        row["customer"]: row
        for row in merged["customers"]
    }

    classification_cache = {}

    for row in rows:

        if row["risk_code"] not in AGING_CODES:

            continue

        if not is_fresh_record(row) or row.get('assessment_health') != 'VERIFIED':

            continue

        customer = row["customer"]

        if customer not in classification_cache:

            classification_cache[customer] = (
                classify_customer(
                    customer,
                    settings,
                )
            )

        classification = (
            classification_cache[customer]
        )

        if (
            classification["classification"]
            != "Commercial"
            or classification["disabled"]
        ):

            continue

        if customer not in customers:

            from payment_recovery.credit.policy import (
                get_unified_credit_profile,
            )

            profile = get_unified_credit_profile(
                customer
            )

            customers[customer] = {
                "customer": customer,
                "customer_name":
                    profile["customer_name"],
                "total_credit_exposure":
                    profile["total_credit_exposure"],
                "effective_approved_limit":
                    profile.get(
                        "effective_approved_limit"
                    ),
                "assigned_user":
                    profile.get("assigned_user"),
                "severity": "Normal",
                "risk_count": 0,
                "risks": [],
            }

        target = customers[customer]

        codes = {
            risk["code"]
            for risk in target["risks"]
        }

        if row["risk_code"] in codes:

            continue

        target["risks"].append({
            "code": row["risk_code"],
            "severity": row["severity"],
            "message": row["risk_message"],
            "amount": row["risk_amount"],
        })

    rank = {
        "Critical": 4,
        "High": 3,
        "Warning": 2,
        "Review": 1,
        "Normal": 0,
    }

    for row in customers.values():

        row["risk_count"] = len(row["risks"])

        row["severity"] = max(
            (
                risk["severity"]
                for risk in row["risks"]
            ),
            key=lambda value: rank.get(value, 0),
            default="Normal",
        )

    records = sorted(
        customers.values(),
        key=lambda row: (
            -rank.get(row["severity"], 0),
            -flt(row["total_credit_exposure"]),
            row["customer"],
        )
    )

    summary = {
        "customers": len(records),
        "total_risk_events": sum(
            row["risk_count"]
            for row in records
        ),
        "customers_at_risk": sum(
            row["severity"] != "Normal"
            for row in records
        ),
    }

    for severity in rank:

        summary[severity.lower()] = sum(
            row["severity"] == severity
            for row in records
        )

    summary["high_and_critical_exposure"] = flt(
        sum(
            max(
                flt(row["total_credit_exposure"]),
                0,
            )
            for row in records
            if row["severity"] in (
                "High", "Critical"
            )
        ),
        2,
    )

    merged["customers"] = records

    merged["summary"] = summary

    merged["risk_counts"] = dict(Counter(
        risk["code"]
        for row in records
        for risk in row["risks"]
    ))

    merged["aging_summary"] = (
        summarize_aging_records(
            rows
        )
    )

    return merged
