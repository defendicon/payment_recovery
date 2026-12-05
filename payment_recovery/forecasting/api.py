from payment_recovery.configuration.scope import company_endpoint
from payment_recovery.security.read_scope import scoped_read
import frappe

from payment_recovery.recovery import get_settings
from payment_recovery.forecasting.engine import calculate
from payment_recovery.forecasting.behavioral import (
    calculate_behavioral,
)
from payment_recovery.forecasting.planning import build_plan


def build_forecast(settings, days=None, customer=None,
                   preview=False):

    result = calculate(
        settings,
        days=days or settings.get("forecast_horizon") or 30,
        customer=customer,
        preview=preview,
    )

    if result["status"] == "DISABLED":
        return result

    result["behavioral"] = {
        "status": "DISABLED",
        "estimated_receipts": 0,
        "customers": [],
    }

    if settings.get("enable_behavioral_forecast"):
        result["behavioral"] = calculate_behavioral(
            settings, result, customer
        )
        result["behavioral"]["status"] = "READY"

    result["summary"]["behavioral_estimate"] = (
        result["behavioral"]["estimated_receipts"]
    )

    result["summary"]["combined_projection"] = round(
        result["summary"]["gross_expected"]
        + result["summary"]["behavioral_estimate"],
        2,
    )

    result["recovery_plan"] = build_plan(
        settings, result, customer
    )

    # Phase 5 financial reconciliation

    from payment_recovery.forecasting.reconciliation import (
        reconcile_forecast,
    )

    result["reconciliation"] = reconcile_forecast(
        settings, result, customer
    )

    return result


@frappe.whitelist()
@company_endpoint(capability='view_dashboard')
@scoped_read
def get_forecast(days=None, customer=None, company=None):

    return build_forecast(
        get_settings(),
        days=days,
        customer=customer,
    )


@frappe.whitelist()
@company_endpoint(capability='view_dashboard')
@scoped_read
def get_forecast_configuration(company=None):

    from payment_recovery.forecasting.engine import check_access
    from payment_recovery.security.policies import can

    settings = get_settings()

    currency = check_access(settings)

    manager = can("manage_settings")

    return {
        "currency": currency,
        "enabled": bool(settings.get("enable_forecasting")),
        "behavioral": bool(settings.get("enable_behavioral_forecast")),
        "recurring": bool(settings.get("enable_recurring_forecast")),
        "targets": bool(settings.get("enable_recovery_targets")),
        "snapshots": bool(settings.get("enable_forecast_snapshots")),
        "automatic": bool(settings.get("enable_automatic_forecast")),
        "can_manage": manager,
        "horizon": settings.get("forecast_horizon") or 30,
    }


@frappe.whitelist()
@company_endpoint(capability='manage_settings')
@scoped_read
def preview_forecast(days=None, company=None):

    from payment_recovery.security.policies import require

    require("manage_settings")

    settings = get_settings()

    settings.enable_behavioral_forecast = 1
    settings.enable_recurring_forecast = 1

    return build_forecast(
        settings,
        days=days,
        preview=True,
    )

# Phase 5 Customer Workspace Forecast API

@frappe.whitelist()
@company_endpoint(capability='view_dashboard')
@scoped_read
def get_customer_forecast_panel(customer, days=None, company=None):

    from frappe.utils import cint
    from payment_recovery.forecasting.engine import (
        check_access,
        permitted_accounts,
    )
    from payment_recovery.security.policies import can

    settings = get_settings()
    currency = check_access(settings)

    if not isinstance(customer, str) or not customer.strip():
        frappe.throw("Customer is required.")

    customer = customer.strip()

    allowed = {
        row.customer
        for row in permitted_accounts(settings)
    }

    if customer not in allowed:
        frappe.throw(
            "Customer forecast access denied.",
            frappe.PermissionError,
        )

    days = cint(
        days or settings.get("forecast_horizon") or 30
    )

    if days < 1 or days > 90:
        frappe.throw("Forecast horizon must be 1 to 90 days.")

    enabled = bool(settings.get("enable_forecasting"))
    manager = can("manage_settings")

    if not enabled and not manager:
        return {"status": "DISABLED"}

    if not enabled:
        settings.enable_behavioral_forecast = 1
        settings.enable_recurring_forecast = 1

    result = build_forecast(
        settings,
        days=days,
        customer=customer,
        preview=not enabled,
    )

    if result.get("status") == "DISABLED":
        return {"status": "DISABLED"}

    plan = [
        row for row in result.get("recovery_plan", [])
        if row.get("customer") == customer
    ]

    return {
        "status": "READY" if enabled else "PREVIEW",
        "customer": customer,
        "currency": currency,
        "from_date": result.get("from_date"),
        "to_date": result.get("to_date"),
        "summary": result.get("summary", {}),
        "recovery_plan": plan,
        "reconciliation": result.get("reconciliation", {}),
        "target_achievement": get_customer_targets(
            settings, customer
        ),
        "targets_enabled": bool(
            settings.get("enable_recovery_targets")
        ),
        "accounting_writes": 0,
    }

def get_customer_targets(settings, customer):

    from payment_recovery.forecasting.targets import (
        customer_target_achievement,
    )

    return customer_target_achievement(
        settings, customer
    )
