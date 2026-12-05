from collections import defaultdict

from payment_recovery.configuration.scope import company_endpoint
from payment_recovery.security.read_scope import scoped_read
import frappe
from frappe.utils import getdate, today

from payment_recovery.recovery import get_settings

from payment_recovery.security.policies import require

from payment_recovery.forecasting.engine import (
    check_access,
    permitted_accounts,
    actual_receipts,
    money,
    ZERO,
)

DT = "Recovery Target"


def management_access(settings):
    require("manage_settings")
    return check_access(settings)


def performance(settings, start_date, end_date):

    currency = management_access(settings)

    # Phase 5 management performance scope

    from payment_recovery.forecasting.access import (
        require_full_company,
    )

    require_full_company(settings)

    start = getdate(start_date)
    end = getdate(end_date)

    if end < start or (end - start).days > 365:
        frappe.throw("Invalid performance period.")

    accounts = permitted_accounts(settings)

    account_map = {}

    for row in accounts:
        if row.customer in account_map:
            frappe.throw("Duplicate recovery account.")

        account_map[row.customer] = row

    receipts = actual_receipts(
        settings,
        sorted(account_map),
        start,
        end,
    )

    # Phase 5 historical receipt attribution

    from payment_recovery.forecasting.attribution import (
        build_attribution,
    )

    receipts = build_attribution(
        settings, accounts, receipts
    )

    customer_totals = defaultdict(lambda: ZERO)
    officer_totals = defaultdict(lambda: ZERO)

    for row in receipts:

        amount = money(row["amount"])

        customer = row["customer"]

        officer = row["historical_officer"]

        customer_totals[customer] += amount

        officer_totals[officer] += amount

    targets = frappe.get_list(
        DT,
        filters={
            "company": settings.company,
            "target_status": "Active",
            "from_date": ["<=", end],
            "to_date": [">=", start],
        },
        fields=[
            "name", "target_scope",
            "assigned_user", "customer",
            "from_date", "to_date",
            "target_amount", "currency",
        ],
        limit_page_length=0,
    )

    target_rows = []

    for target in targets:

        if not frappe.has_permission(
            DT, "read", doc=target.name,
            ignore_share_permissions=True,
        ):
            continue

        if target.currency != currency:
            frappe.throw("Target currency mismatch.")

        period_start = max(
            start, getdate(target.from_date)
        )

        period_end = min(
            end, getdate(target.to_date)
        )

        period_receipts = [
            row for row in receipts
            if period_start <= getdate(row["date"]) <= period_end
        ]

        if target.target_scope == "Customer":

            period_receipts = [
                row for row in period_receipts
                if row["customer"] == target.customer
            ]

        elif target.target_scope == "Officer":

            period_receipts = [
                row for row in period_receipts
                if row["historical_officer"]
                   == target.assigned_user
            ]

        full_days = (
            getdate(target.to_date)
            - getdate(target.from_date)
        ).days + 1

        overlap_days = (
            period_end - period_start
        ).days + 1

        planned = money(target.target_amount)

        from payment_recovery.forecasting.precision import (
            normalize_estimate,
        )

        period_target = normalize_estimate(
            planned * overlap_days / full_days
        )

        elapsed_end = min(
            period_end, getdate(today())
        )

        elapsed_days = max(
            0, (elapsed_end - period_start).days + 1
        )

        target_to_date = normalize_estimate(
            planned * elapsed_days / full_days
        )

        actual = sum(
            (money(row["amount"]) for row in period_receipts),
            ZERO,
        )

        target_rows.append({
            "target": target.name,
            "scope": target.target_scope,
            "assigned_user": target.assigned_user,
            "customer": target.customer,
            "period_target": float(period_target),
            "target_to_date": float(target_to_date),
            "actual_receipts": float(actual),
            "shortfall_to_date": float(
                max(ZERO, target_to_date - actual)
            ),
            "achievement_percent": (
                round(float(actual / target_to_date * 100), 2)
                if target_to_date else None
            ),
        })

    return {
        "currency": currency,
        "from_date": str(start),
        "to_date": str(end),
        "total_actual_receipts": float(sum(
            customer_totals.values(), ZERO
        )),
        "officers": [
            {
                "assigned_user": user,
                "actual_receipts": float(amount),
            }
            for user, amount in sorted(officer_totals.items())
        ],
        "targets": target_rows,
        "attribution": (
            "Historical assignment log; same-day changes "
            "and missing history reported separately"
        ),
        "target_distribution": "Calendar-day proportional",
        "accounting_writes": 0,
    }


@frappe.whitelist()
@company_endpoint(capability='manage_settings')
@scoped_read
def get_performance(from_date, to_date, company=None):

    settings = get_settings()

    management_access(settings)

    if not (
        settings.get("enable_forecasting")
        and settings.get("enable_recovery_targets")
    ):
        return {"status": "DISABLED"}

    return performance(settings, from_date, to_date)

def customer_target_achievement(settings, customer):

    from payment_recovery.forecasting.access import (
        management_allowed,
        account_scope,
        target_allowed,
    )

    from payment_recovery.forecasting.precision import (
        normalize_estimate,
    )

    user = frappe.session.user

    if not settings.get("enable_recovery_targets"):
        return {"status": "DISABLED"}

    if not management_allowed(user, settings.company):
        return {"status": "RESTRICTED"}

    if customer not in account_scope(
        user, settings.company
    ):
        frappe.throw(
            "Customer target access denied.",
            frappe.PermissionError,
        )

    current_date = getdate(today())

    rows = frappe.get_list(
        DT,
        filters={
            "company": settings.company,
            "target_scope": "Customer",
            "customer": customer,
            "target_status": "Active",
            "from_date": ["<=", current_date],
            "to_date": [">=", current_date],
        },
        fields=["name"],
        limit_page_length=0,
    )

    result = []

    for row in rows:

        target = frappe.get_doc(DT, row.name)

        target.check_permission("read")

        if not target_allowed(target, user):
            continue

        start = getdate(target.from_date)
        end = getdate(target.to_date)

        full_days = (end - start).days + 1
        elapsed_days = (current_date - start).days + 1

        amount = money(target.target_amount)

        due = normalize_estimate(
            amount * elapsed_days / full_days
        )

        receipts = actual_receipts(
            settings,
            [customer],
            start,
            current_date,
        )

        actual = sum(
            (money(r["amount"]) for r in receipts),
            ZERO,
        )

        result.append({
            "name": target.name,
            "from_date": str(start),
            "to_date": str(end),
            "target_amount": float(amount),
            "target_to_date": float(due),
            "actual_receipts": float(actual),
            "remaining_target": float(
                max(ZERO, amount - actual)
            ),
            "shortfall_to_date": float(
                max(ZERO, due - actual)
            ),
            "achievement_percent": (
                round(float(actual / due * 100), 2)
                if due else None
            ),
        })

    return {
        "status": "READY",
        "targets": result,
        "accounting_writes": 0,
    }
