from math import isfinite

import frappe

from frappe.utils import flt, cint


TOLERANCE = 0.01

MAX_THRESHOLD = 100_000_000_000

DEFAULT_THRESHOLDS = {
    "aging_overdue_threshold": 10000,
    "aging_30_threshold": 10000,
    "aging_60_threshold": 5000,
    "aging_90_threshold": 5000,
    "aging_credit_threshold": 5000,
}

AGING_RISK_CODES = frozenset({
    "OVERDUE_RECEIVABLES",
    "AGING_30_PLUS",
    "AGING_60_PLUS",
    "AGING_90_PLUS",
    "UNALLOCATED_CREDIT",
    "ZERO_NET_OPEN_VOUCHERS",
    "AGING_RECONCILIATION_MISMATCH",
})

SEVERITY_RANK = {
    "Critical": 4,
    "High": 3,
    "Warning": 2,
    "Review": 1,
}

BUCKET_KEYS = (
    "range0",
    "range1",
    "range2",
    "range3",
    "range4",
    "range5",
)


def validate_threshold(value, fieldname):

    if isinstance(value, bool):

        frappe.throw(
            "Invalid aging threshold: " + fieldname
        )

    try:

        amount = float(value)

    except (TypeError, ValueError, OverflowError):

        frappe.throw(
            "Invalid aging threshold: " + fieldname
        )

    if (
        not isfinite(amount)
        or amount < 0.01
        or amount > MAX_THRESHOLD
    ):

        frappe.throw(
            "Aging threshold must be a positive "
            "finite amount: " + fieldname
        )

    return flt(amount, 2)


def get_config(settings):

    config = {
        "enabled": bool(
            cint(settings.get("enable_aging_risk"))
        ),
        "detect_zero_net": bool(
            cint(
                settings.get("aging_detect_zero_net")
                if settings.get("aging_detect_zero_net")
                is not None else 1
            )
        ),
        "detect_mismatch": bool(
            cint(
                settings.get("aging_detect_mismatch")
                if settings.get("aging_detect_mismatch")
                is not None else 1
            )
        ),
    }

    for field, default in DEFAULT_THRESHOLDS.items():

        value = settings.get(field)

        if value is None or value == "":

            value = default

        config[field] = validate_threshold(
            value,
            field
        )

    return config


def amount(value, field, nonnegative=False):

    if value is None or isinstance(value, bool):

        frappe.throw(
            "Missing or invalid aging amount: " + field
        )

    try:

        value = float(value)

    except (TypeError, ValueError, OverflowError):

        frappe.throw(
            "Invalid aging amount: " + field
        )

    if not isfinite(value):

        frappe.throw(
            "Non-finite aging amount: " + field
        )

    if nonnegative and value < 0:

        frappe.throw(
            "Unexpected negative aging amount: " + field
        )

    return flt(value, 2)


def validate_summary(summary):

    if not isinstance(summary, dict):

        frappe.throw("Invalid aging summary.")

    positive = amount(
        summary.get("positive_outstanding"),
        "positive_outstanding",
        True
    )

    credits = amount(
        summary.get("total_credit_amount"),
        "total_credit_amount",
        True
    )

    net = amount(
        summary.get("net_receivable"),
        "net_receivable"
    )

    overdue = amount(
        summary.get("positive_overdue"),
        "positive_overdue",
        True
    )

    payment_credit = amount(
        summary.get("payment_credit"),
        "payment_credit",
        True
    )

    if overdue > positive + TOLERANCE:

        frappe.throw(
            "Overdue balance exceeds positive outstanding."
        )

    if payment_credit > credits + TOLERANCE:

        frappe.throw(
            "Payment credits exceed total credits."
        )

    if abs(
        flt(positive - credits - net, 2)
    ) > TOLERANCE:

        frappe.throw(
            "Aging positive and credit balances "
            "do not reconcile."
        )

    rows = summary.get("buckets")

    if not isinstance(rows, list) or len(rows) != 6:

        frappe.throw(
            "Invalid aging bucket structure."
        )

    buckets = {}

    for row in rows:

        if not isinstance(row, dict):

            frappe.throw("Invalid aging bucket.")

        key = row.get("key")

        if key not in BUCKET_KEYS or key in buckets:

            frappe.throw(
                "Invalid or duplicate aging bucket."
            )

        buckets[key] = amount(
            row.get("positive"),
            key,
            True
        )

    if abs(
        flt(sum(buckets.values()) - positive, 2)
    ) > TOLERANCE:

        frappe.throw(
            "Positive aging buckets do not reconcile."
        )

    if not summary.get("buckets_reconciled"):

        frappe.throw(
            "Native aging buckets require review."
        )

    return {
        "positive": positive,
        "credits": credits,
        "net": net,
        "overdue": overdue,
        "payment_credit": payment_credit,
        "buckets": buckets,
    }


def calculate_collectible_amounts(summary):

    values = validate_summary(summary)

    buckets = values["buckets"]

    gross_30 = flt(
        sum(
            buckets[key]
            for key in (
                "range2",
                "range3",
                "range4",
                "range5",
            )
        ),
        2
    )

    gross_60 = flt(
        sum(
            buckets[key]
            for key in (
                "range3",
                "range4",
                "range5",
            )
        ),
        2
    )

    gross_90 = flt(
        buckets["range4"] + buckets["range5"],
        2
    )

    # Deduct available credits conservatively.
    # This is a risk estimate, not a payment allocation.

    def collectible(gross):

        return flt(
            max(
                min(
                    gross - values["credits"],
                    values["net"],
                    values["overdue"]
                ),
                0
            ),
            2
        )

    return {
        **values,
        "gross_30_plus": gross_30,
        "gross_60_plus": gross_60,
        "gross_90_plus": gross_90,
        "collectible_overdue":
            collectible(values["overdue"]),
        "collectible_30_plus":
            collectible(gross_30),
        "collectible_60_plus":
            collectible(gross_60),
        "collectible_90_plus":
            collectible(gross_90),
    }


def evaluate_aging_risks(
    summary,
    config,
    reconciliation=None,
    classification="Commercial",
    disabled=False,
):

    if (
        classification != "Commercial"
        or disabled
    ):

        return []

    values = calculate_collectible_amounts(
        summary
    )

    risks = []

    def add(code, severity, message, risk_amount=None):

        risks.append({
            "code": code,
            "severity": severity,
            "message": message,
            "amount": risk_amount,
        })

    # A confirmed reconciliation mismatch prevents
    # reliable recovery-risk classification.

    mismatch = (
        reconciliation is not None
        and reconciliation.get("reconciled") is False
    )

    if mismatch:

        if config["detect_mismatch"]:

            add(
                "AGING_RECONCILIATION_MISMATCH",
                "High",
                "Accounting reconciliation requires review."
            )

        return risks

    # One recovery aging risk per customer:
    # highest applicable severity takes priority.

    tiers = [
        (
            "AGING_90_PLUS",
            "Critical",
            "collectible_90_plus",
            "aging_90_threshold",
            "Collectible receivables exceed 90 days."
        ),
        (
            "AGING_60_PLUS",
            "High",
            "collectible_60_plus",
            "aging_60_threshold",
            "Collectible receivables exceed 60 days."
        ),
        (
            "AGING_30_PLUS",
            "High",
            "collectible_30_plus",
            "aging_30_threshold",
            "Collectible receivables exceed 30 days."
        ),
        (
            "OVERDUE_RECEIVABLES",
            "Warning",
            "collectible_overdue",
            "aging_overdue_threshold",
            "Material collectible overdue receivables."
        )
    ]

    for code, severity, key, threshold, message in tiers:

        value = values[key]

        if value >= config[threshold]:

            add(
                code,
                severity,
                message,
                value
            )

            break

    # Accounting reviews are separate from recovery.

    if (
        values["payment_credit"]
        >= config["aging_credit_threshold"]
    ):

        add(
            "UNALLOCATED_CREDIT",
            "Review",
            (
                "Negative payment voucher balance "
                "requires allocation or advance review."
            ),
            values["payment_credit"]
        )

    if (
        config["detect_zero_net"]
        and abs(values["net"]) <= TOLERANCE
        and values["positive"] > TOLERANCE
        and values["credits"] > TOLERANCE
    ):

        add(
            "ZERO_NET_OPEN_VOUCHERS",
            "Review",
            (
                "Net balance is zero but debit and "
                "credit vouchers remain open."
            ),
            values["positive"]
        )

    risks.sort(
        key=lambda row: (
            -SEVERITY_RANK[row["severity"]],
            row["code"]
        )
    )

    return risks
