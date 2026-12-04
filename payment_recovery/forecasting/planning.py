from collections import defaultdict
from payment_recovery.forecasting.precision import (
    normalize_outstanding,
)
from payment_recovery.recovery import get_exclusion_reason

from frappe.utils import getdate

from payment_recovery.recovery import get_customer_balances

from payment_recovery.forecasting.engine import (
    permitted_accounts,
    money,
    ZERO,
)


def build_plan(settings, result, customer=None):

    accounts = permitted_accounts(settings, customer)

    allowed_customers = {
        row.customer for row in accounts
    }

    balances = {
        row.customer: normalize_outstanding(row.outstanding)
        for row in get_customer_balances(settings)
        if row.customer in allowed_customers
        and not row.disabled
        and not get_exclusion_reason(row, settings)
    }

    upcoming = defaultdict(lambda: ZERO)
    overdue = defaultdict(lambda: ZERO)
    estimates = defaultdict(lambda: ZERO)

    for row in result["forecast"]:
        upcoming[row["customer"]] += money(row["amount"])

    for row in result["overdue"]:
        overdue[row["customer"]] += money(row["amount"])

    for row in result.get("behavioral", {}).get("customers", []):
        estimates[row["customer"]] += money(
            row["estimated_receipts"]
        )

    priorities = {
        "Critical": 4,
        "High": 3,
        "Normal": 2,
        "Medium": 2,
        "Low": 1,
    }

    rows = []

    for account in accounts:

        if account.recovery_status != "Active":
            continue

        balance = max(
            ZERO,
            balances.get(account.customer, ZERO),
        )

        if balance <= ZERO:
            continue

        backlog = overdue[account.customer]

        expected = upcoming[account.customer]

        estimated = estimates[account.customer]

        if backlog > ZERO:
            action = "Recover overdue promises"

        elif expected > ZERO:
            action = "Monitor upcoming promises"

        elif estimated > ZERO:
            action = "Confirm estimated recovery"

        else:
            action = "Obtain payment commitment"

        rows.append({
            "customer": account.customer,
            "customer_name": account.customer_name,
            "assigned_user": account.assigned_user,
            "recovery_account": account.name,
            "priority": account.priority,
            "outstanding": float(balance),
            "overdue": float(backlog),
            "committed": float(expected),
            "estimated": float(estimated),
            "next_followup_date": str(
                account.next_followup_date or ""
            ),
            "recommended_action": action,
        })

    rows.sort(
        key=lambda row: (
            row["overdue"] > 0,
            priorities.get(row["priority"], 0),
            row["overdue"],
            row["outstanding"],
        ),
        reverse=True,
    )

    return rows
