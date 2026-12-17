from decimal import Decimal, ROUND_HALF_UP

from payment_recovery.security.policies import can, require, can_access_company, require_account
from payment_recovery.configuration.scope import company_endpoint
import frappe
from frappe.utils import flt, today, getdate
from payment_recovery.recovery import (
    get_settings,
    get_customer_balances,
    sync_customer_balances,
)


def check_access():
    require("view_dashboard")

    if not frappe.has_permission(
        "Customer Recovery Account", "read"
    ):
        frappe.throw(
            "Recovery access denied.",
            frappe.PermissionError,
        )


@frappe.whitelist()
@company_endpoint()
def get_dashboard(company=None):

    check_access()

    settings = get_settings()
    if not can_access_company(settings.company):
        frappe.throw(
            "Company access denied.",
            frappe.PermissionError
        )

    current_date = getdate(today())

    rows = frappe.get_list(
        "Customer Recovery Account",
        filters={
            "company": settings.company,
            "recovery_status": "Active",
            "outstanding_balance": [
                ">=", max(0.01, flt(settings.minimum_balance))
            ],
        },
        fields=[
            "name",
            "customer",
            "customer_name",
            "outstanding_balance",
            "invoice_overdue",
            "priority",
            "last_payment_date",
            "last_payment_amount",
            "last_followup_date",
            "next_followup_date",
            "assigned_user",
            "followup_interval",
        ],
        order_by="outstanding_balance desc",
        limit_page_length=0,
    )

    summary = {
        "total_outstanding": 0,
        "active_customers": len(rows),
        "high_priority": 0,
        "due_today": 0,
        "missed_followups": 0,
        "upcoming": 0,
        "unscheduled": 0,
    }

    for row in rows:

        summary["total_outstanding"] += flt(
            row.outstanding_balance
        )

        if row.priority in ("High", "Critical"):
            summary["high_priority"] += 1

        if not row.next_followup_date:

            row.followup_status = "Unscheduled"
            summary["unscheduled"] += 1

        else:

            due = getdate(row.next_followup_date)

            if due < current_date:
                row.followup_status = "Missed"
                summary["missed_followups"] += 1

            elif due == current_date:
                row.followup_status = "Due Today"
                summary["due_today"] += 1

            else:
                row.followup_status = "Upcoming"
                summary["upcoming"] += 1

    summary["total_outstanding"] = flt(
        summary["total_outstanding"], 2
    )

    return {
        "company": settings.company,
        "currency": frappe.db.get_value(
            "Company",
            settings.company,
            "default_currency",
        ),
        "date": today(),
        "last_sync": settings.last_sync,
        "summary": summary,
        "customers": rows,
        "can_sync": can("refresh_balances"),
        "can_create_followup": can("record_followup"),
        "can_create_commitment": can("create_commitment"),
        "can_whatsapp": can("whatsapp_reminder"),
        "can_manage_settings": can("manage_settings"),
    }


def _pending_orders(account, settings):
    """Use the unbilled share of submitted orders, in company currency."""
    if not frappe.has_permission("Sales Order", "read", ignore_share_permissions=True):
        return None
    filters = {
        "company": account.company, "customer": account.customer,
        "docstatus": 1, "status": ["!=", "Closed"], "per_billed": ["<", 100],
    }
    fields = ["name", "transaction_date", "base_grand_total", "per_billed"]
    orders = frappe.get_list("Sales Order", filters=filters.copy(), fields=fields,
                             order_by="transaction_date desc, name desc", limit_page_length=0)
    # Never present a restricted subset as the complete customer exposure.
    expected = frappe.get_all("Sales Order", filters=filters, pluck="name", limit_page_length=0)
    if {r.name for r in orders} != set(expected):
        return None

    pending = Decimal("0")
    items = []
    cent = Decimal("0.01")
    for order in orders:
        if any(order.get(field) is None for field in fields):
            return None
        percent = Decimal(str(order.per_billed))
        amount = Decimal(str(order.base_grand_total)) * (100 - percent) / 100
        pending += amount
        items.append({"name": order.name, "date": order.transaction_date,
                      "billed": percent, "remaining": amount.quantize(cent, rounding=ROUND_HALF_UP)})
    pending = pending.quantize(cent, rounding=ROUND_HALF_UP)
    # A newly posted invoice can reduce the unbilled share before the next queue sync.
    balances = get_customer_balances(settings, customer=account.customer)
    current = Decimal(str(balances[0].outstanding if balances else 0))
    return {"current": current, "pending": pending, "expected": current + pending, "items": items}


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_account_summary(recovery_account: str, company=None):
    """Read one selected account using the same company and assignment checks."""
    from payment_recovery.followup import ACTIVE_STATUSES
    from payment_recovery.whatsapp import normalize_mobile

    check_access()
    account = frappe.get_doc("Customer Recovery Account", recovery_account)
    require_account(account, "view_dashboard")
    account.check_permission("read")
    settings = get_settings()
    if account.company != settings.company or account.recovery_status != "Active":
        frappe.throw("Recovery account unavailable.", frappe.PermissionError)

    filters = {
        "company": account.company,
        "customer": account.customer,
        "recovery_account": account.name,
    }
    history = None
    if frappe.has_permission("Payment Recovery Follow-up", "read"):
        history = frappe.get_list(
            "Payment Recovery Follow-up",
            filters=filters.copy(),
            fields=["followup_datetime", "contact_method", "outcome", "remarks"],
            order_by="followup_datetime desc, creation desc",
            limit_page_length=5,
        )

    promises = None
    if frappe.has_permission("Customer Payment Commitment", "read"):
        promises = frappe.get_list(
            "Customer Payment Commitment",
            filters={**filters, "commitment_status": ["in", list(ACTIVE_STATUSES)]},
            fields=["promised_date", "remaining_amount", "commitment_status"],
            order_by="promised_date asc",
            limit_page_length=3,
        )

    numbers = []
    if can("whatsapp_reminder"):
        customer = frappe.get_doc("Customer", account.customer)
        customer.check_permission("read")
        for field in ("mobile_no", "custom_secondary_mobile_number"):
            mobile = normalize_mobile(customer.get(field))
            if mobile and mobile not in numbers:
                numbers.append(mobile)

    return {"history": history, "promises": promises, "numbers": numbers,
            "orders": _pending_orders(account, settings),
            "invoices": bool(frappe.has_permission("Sales Invoice", "read", ignore_share_permissions=True)),
            "payments": bool(frappe.has_permission("Payment Entry", "read", ignore_share_permissions=True)),
            "ledger": all(frappe.has_permission(dt, "read", ignore_share_permissions=True)
                          for dt in ("Account", "GL Entry"))}


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def refresh_balances(company=None):

    check_access()

    require("refresh_balances")

    settings = get_settings()

    if not can_access_company(settings.company):
        frappe.throw(
            "Company access denied.",
            frappe.PermissionError
        )

    with frappe.cache.lock(
        "payment_recovery_balance_sync",
        timeout=600,
        blocking_timeout=1,
    ):
        try:
            result = sync_customer_balances(dry_run=False)
            frappe.db.commit()
        except Exception:
            frappe.db.rollback()
            raise

    return {
        key: value
        for key, value in result.items()
        if key == "mode"
    }
