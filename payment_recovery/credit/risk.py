import frappe

from frappe.utils import (
    flt,
    today,
    getdate,
    date_diff,
    now_datetime,
)

from payment_recovery.credit.exposure import (
    check_credit_access,
)

from payment_recovery.credit.api import (
    get_dashboard,
)

from payment_recovery.credit.policy import (
    get_unified_credit_profile,
)


NEAR_LIMIT_PERCENT = 80

TEMPORARY_EXPIRY_DAYS = 3

BALANCE_TOLERANCE = 0.01

SEVERITY_RANK = {
    "Critical": 4,
    "High": 3,
    "Warning": 2,
    "Review": 1,
    "Normal": 0,
}


def evaluate_risks(
    profile,
    broken_commitments=0,
    as_of=None,
):

    current = getdate(as_of or today())

    risks = []

    def add(code, severity, message, amount=None):

        risks.append({
            "code": code,
            "severity": severity,
            "message": message,
            "amount": amount,
        })

    if (
        profile["classification"] != "Commercial"
        or profile["customer_disabled"]
    ):
        return []

    exposure = flt(
        profile["total_credit_exposure"], 2
    )

    limit = profile.get(
        "effective_approved_limit"
    )

    metrics = profile.get(
        "approved_policy_metrics"
    ) or {}

    utilization = metrics.get(
        "credit_utilization"
    )

    if limit is None or flt(limit) <= 0:

        if exposure > 0:

            add(
                "POLICY_MISSING",
                "High",
                "Positive exposure without approved credit policy.",
                exposure,
            )

    elif exposure > flt(limit):

        add(
            "CREDIT_LIMIT_EXCEEDED",
            "Critical",
            "Approved credit limit exceeded.",
            flt(exposure - flt(limit), 2),
        )

    elif exposure == flt(limit):

        add(
            "CREDIT_LIMIT_REACHED",
            "High",
            "Approved credit limit fully utilized.",
            exposure,
        )

    elif (
        utilization is not None
        and utilization >= NEAR_LIMIT_PERCENT
    ):

        add(
            "NEAR_CREDIT_LIMIT",
            "Warning",
            "Customer is approaching the approved credit limit.",
        )

    if profile.get("credit_hold"):

        add(
            "ACTIVE_CREDIT_HOLD",
            "High",
            "Customer credit facility is on hold.",
            exposure,
        )

        if profile.get(
            "hold_details", {}
        ).get("review_due"):

            add(
                "HOLD_REVIEW_DUE",
                "High",
                "Credit hold management review is due.",
            )

    expiry = profile.get("temporary_expiry")

    if expiry and flt(
        profile.get("temporary_additional_limit")
    ) > 0:

        remaining = date_diff(
            getdate(expiry), current
        )

        if 0 <= remaining <= TEMPORARY_EXPIRY_DAYS:

            add(
                "TEMPORARY_CREDIT_EXPIRING",
                "Warning",
                f"Temporary credit expires in {remaining} day(s).",
                flt(
                    profile["temporary_additional_limit"],
                    2,
                ),
            )

    orders = profile.get(
        "order_details"
    ) or {}

    overdue = int(
        orders.get("overdue_delivery_orders") or 0
    )

    if overdue > 0:

        add(
            "OVERDUE_SALES_ORDERS",
            "Warning",
            f"{overdue} pending sales order(s) have overdue deliveries.",
        )

    if not profile.get("payment_terms"):

        add(
            "PAYMENT_TERMS_MISSING",
            "Review",
            "No native payment terms configured.",
        )

    difference = profile.get(
        "balance_difference"
    )

    if (
        difference is not None
        and abs(flt(difference)) > BALANCE_TOLERANCE
    ):

        add(
            "BALANCE_DIFFERENCE",
            "Review",
            "Native GL and recovery balances require reconciliation.",
            flt(difference, 2),
        )

    if broken_commitments > 0:

        add(
            "BROKEN_PAYMENT_COMMITMENT",
            "High",
            f"{broken_commitments} overdue or broken commitment(s) recorded.",
        )

    risks.sort(
        key=lambda row: (
            -SEVERITY_RANK[row["severity"]],
            row["code"],
        )
    )

    return risks


def highest_severity(risks):

    if not risks:

        return "Normal"

    return max(
        (row["severity"] for row in risks),
        key=lambda value: SEVERITY_RANK[value],
    )


def get_broken_commitment_counts(company):

    rows = frappe.get_list(
        "Customer Payment Commitment",
        filters={
            "company": company,
            "commitment_status": [
                "in",
                [
                    "Broken Promise",
                    "Partially Paid - Overdue",
                ],
            ],
        },
        fields=[
            "customer",
            "name",
        ],
        limit_page_length=0,
    )

    counts = {}

    for row in rows:

        counts[row.customer] = (
            counts.get(row.customer, 0) + 1
        )

    return counts


def get_risk_overview():

    settings = check_credit_access()

    dashboard = get_dashboard()

    broken = get_broken_commitment_counts(
        settings.company
    )

    customers = []

    for row in dashboard["customers"]:

        profile = get_unified_credit_profile(
            row["customer"]
        )

        risks = evaluate_risks(
            profile,
            broken.get(row["customer"], 0),
        )

        customers.append({
            "customer": row["customer"],
            "customer_name":
                row["customer_name"],
            "total_credit_exposure":
                row["total_credit_exposure"],
            "effective_approved_limit":
                row["effective_approved_limit"],
            "assigned_user":
                row["assigned_user"],
            "severity":
                highest_severity(risks),
            "risk_count": len(risks),
            "risks": risks,
        })

    customers.sort(
        key=lambda row: (
            -SEVERITY_RANK[row["severity"]],
            -row["total_credit_exposure"],
            row["customer"],
        )
    )

    summary = {
        "customers": len(customers),
        "total_risk_events": sum(
            row["risk_count"]
            for row in customers
        ),
    }

    for severity in SEVERITY_RANK:

        summary[severity.lower()] = sum(
            row["severity"] == severity
            for row in customers
        )

    summary["customers_at_risk"] = sum(
        row["severity"] != "Normal"
        for row in customers
    )

    summary["high_and_critical_exposure"] = flt(
        sum(
            max(
                row["total_credit_exposure"],
                0,
            )
            for row in customers
            if row["severity"] in (
                "High", "Critical"
            )
        ),
        2,
    )

    risk_counts = {}

    for customer in customers:

        for risk in customer["risks"]:

            code = risk["code"]

            risk_counts[code] = (
                risk_counts.get(code, 0) + 1
            )

    return {
        "company": settings.company,
        "currency": dashboard["currency"],
        "mode": "PREVIEW",
        "calculated_on": str(now_datetime()),
        "summary": summary,
        "risk_counts": risk_counts,
        "customers": customers,
        "notifications_sent": 0,
        "sales_blocking_enabled": False,
    }
