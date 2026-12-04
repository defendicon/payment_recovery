"""Read-only reconciliation of promises and live receivables."""

from collections import defaultdict

from payment_recovery.forecasting.engine import (
    permitted_accounts,
    money,
    ZERO,
)

from payment_recovery.forecasting.precision import (
    normalize_outstanding,
)

from payment_recovery.recovery import (
    get_customer_balances,
    get_exclusion_reason,
)


def reconcile_forecast(settings, result, customer=None):

    accounts = permitted_accounts(settings, customer)

    allowed = {
        row.customer for row in accounts
    }

    balances = {
        row.customer: normalize_outstanding(row.outstanding)
        for row in get_customer_balances(settings)
        if row.customer in allowed
        and not row.disabled
        and not get_exclusion_reason(row, settings)
    }

    upcoming = defaultdict(lambda: ZERO)
    overdue = defaultdict(lambda: ZERO)
    estimates = defaultdict(lambda: ZERO)

    for row in result.get("forecast", []):

        upcoming[row["customer"]] += money(
            row["amount"]
        )

    for row in result.get("overdue", []):

        overdue[row["customer"]] += money(
            row["amount"]
        )

    for row in result.get(
        "behavioral", {}
    ).get("customers", []):

        estimates[row["customer"]] += money(
            row["estimated_receipts"]
        )

    details = []

    for account in accounts:

        name = account.customer

        outstanding = balances.get(name, ZERO)

        promised = upcoming[name] + overdue[name]

        projection = upcoming[name] + estimates[name]

        details.append({
            "customer": name,
            "outstanding": float(outstanding),
            "upcoming_promises": float(upcoming[name]),
            "overdue_promises": float(overdue[name]),
            "total_promises": float(promised),
            "excess_promises": float(
                max(ZERO, promised - outstanding)
            ),
            "gross_projection": float(projection),
            "balance_capped_projection": float(
                min(outstanding, projection)
            ),
            "recoverable_overdue_cap": float(
                min(outstanding, overdue[name])
            ),
            "review_required": promised > outstanding,
        })

    return {
        "customers": details,
        "review_required": sum(
            row["review_required"] for row in details
        ),
        "total_excess_promises": float(sum(
            (money(row["excess_promises"])
             for row in details),
            ZERO,
        )),
        "balance_capped_projection": float(sum(
            (money(row["balance_capped_projection"])
             for row in details),
            ZERO,
        )),
        "basis": "Live receivables cap; not an advance-adjusted net cash forecast",
        "accounting_writes": 0,
    }
