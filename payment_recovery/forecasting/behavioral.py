from collections import defaultdict
from payment_recovery.forecasting.precision import (
    normalize_outstanding,
    normalize_estimate,
)
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

import frappe
from frappe.utils import getdate, today, cint

from payment_recovery.recovery import (
    get_customer_balances,
    get_exclusion_reason,
)

from payment_recovery.forecasting.engine import (
    actual_receipts,
    permitted_accounts,
    money,
    ZERO,
)


def calculate_behavioral(settings, result, customer=None):

    history_days = cint(
        settings.get("forecast_history_days") or 90
    )

    if not 30 <= history_days <= 365:
        frappe.throw(
            "Historical analysis must be 30 to 365 days."
        )

    start = getdate(result["from_date"])
    end = getdate(result["to_date"])

    horizon = (end - start).days + 1

    history_end = getdate(today()) - timedelta(days=1)

    history_start = history_end - timedelta(
        days=history_days - 1
    )

    accounts = permitted_accounts(settings, customer)

    customers = sorted({
        row.customer for row in accounts
    })

    receipts = actual_receipts(
        settings,
        customers,
        history_start,
        history_end,
    )

    balances = {
        row.customer: row
        for row in get_customer_balances(settings)
        if row.customer in customers
    }

    history = defaultdict(list)

    for receipt in receipts:
        history[receipt["customer"]].append(receipt)

    reserved = defaultdict(lambda: ZERO)

    for row in result["forecast"] + result["overdue"]:
        reserved[row["customer"]] += money(row["amount"])

    estimates = []

    for account in accounts:

        if account.recovery_status != "Active":
            continue

        balance = balances.get(account.customer)

        if not balance or balance.disabled:
            continue

        if get_exclusion_reason(balance, settings):
            continue

        outstanding = normalize_outstanding(
            balance.outstanding
        )

        if outstanding < money(
            settings.minimum_balance or 0
        ):
            continue

        records = history[account.customer]

        payment_dates = sorted({
            row["date"] for row in records
        })

        if len(payment_dates) < 3:
            continue

        historical_total = sum(
            (money(row["amount"]) for row in records),
            ZERO,
        )

        daily_average = (
            historical_total / Decimal(history_days)
        )

        historical_projection = money(
            (daily_average * Decimal(horizon)).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )
        )

        available_balance = max(
            ZERO,
            outstanding - reserved[account.customer],
        )

        incremental_projection = max(
            ZERO,
            historical_projection
            - reserved[account.customer],
        )

        estimate = min(
            available_balance,
            incremental_projection,
        )

        if estimate <= ZERO:
            continue

        last_payment = getdate(payment_dates[-1])

        inactivity = (
            getdate(today()) - last_payment
        ).days

        if inactivity > 30:
            confidence = "Low"

        elif len(payment_dates) >= 12 and inactivity <= 7:
            confidence = "High"

        elif len(payment_dates) >= 5 and inactivity <= 21:
            confidence = "Medium"

        else:
            confidence = "Low"

        estimates.append({
            "customer": account.customer,
            "customer_name": account.customer_name,
            "assigned_user": account.assigned_user,
            "recovery_account": account.name,
            "outstanding": float(outstanding),
            "historical_receipts": float(historical_total),
            "payment_days": len(payment_dates),
            "last_payment_date": str(last_payment),
            "average_daily_receipts": float(
                money(
                    daily_average.quantize(
                        Decimal("0.01"),
                        rounding=ROUND_HALF_UP,
                    )
                )
            ),
            "existing_promises": float(
                reserved[account.customer]
            ),
            "estimated_receipts": float(estimate),
            "confidence": confidence,
        })

    estimates.sort(
        key=lambda row: row["estimated_receipts"],
        reverse=True,
    )

    total = sum(
        (money(row["estimated_receipts"])
         for row in estimates),
        ZERO,
    )

    return {
        "history_from": str(history_start),
        "history_to": str(history_end),
        "historical_days": history_days,
        "estimated_receipts": float(total),
        "estimated_customers": len(estimates),
        "customers": estimates,
        "method": "Historical daily average with outstanding and promise caps",
        "confidence_method": "Payment frequency and recency heuristic",
    }
