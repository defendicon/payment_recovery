from collections import defaultdict
from datetime import timedelta

import frappe

from frappe.utils import getdate, today, cint

from payment_recovery.recovery import get_settings
from payment_recovery.security.policies import (
    require,
    can_access_account,
    can_access_company,
)
from payment_recovery.commitments import (
    service,
    agreements,
    generation,
)

ACCOUNT = "Customer Recovery Account"
COMMITMENT = "Customer Payment Commitment"
AGREEMENT = "Recurring Payment Agreement"
PAYMENT = "Payment Entry"

ZERO = service.ZERO
money = service.money


def check_access(settings):
    require("view_dashboard")

    if not settings.enabled:
        frappe.throw("Payment Recovery is disabled.")

    if not can_access_company(settings.company):
        frappe.throw("Company access denied.", frappe.PermissionError)

    currency = frappe.db.get_value(
        "Company", settings.company, "default_currency"
    )

    account_currency = frappe.db.get_value(
        "Account", settings.receivable_account, "account_currency"
    )

    if not currency or currency != account_currency:
        frappe.throw("Unsupported forecasting currency.")

    return currency


def permitted_accounts(settings, customer=None):
    filters = {"company": settings.company}

    if customer:
        filters["customer"] = customer

    rows = frappe.get_list(
        ACCOUNT,
        filters=filters,
        fields=[
            "name", "company", "customer",
            "customer_name", "assigned_user",
            "recovery_status", "outstanding_balance",
            "priority", "next_followup_date",
        ],
        limit_page_length=0,
    )

    result = []

    for row in rows:
        if not can_access_account(row):
            continue

        if not frappe.has_permission(
            ACCOUNT, "read", doc=row.name,
            ignore_share_permissions=True,
        ):
            continue

        result.append(row)

    if customer and not result:
        frappe.throw("Customer access denied.", frappe.PermissionError)

    return result


def read_records(doctype, filters, fields):
    if not frappe.has_permission(doctype, "read"):
        frappe.throw(
            "Read permission required: " + doctype,
            frappe.PermissionError,
        )

    rows = frappe.get_list(
        doctype,
        filters=filters,
        fields=fields,
        limit_page_length=0,
    )

    return [
        row for row in rows
        if frappe.has_permission(
            doctype, "read", doc=row.name,
            ignore_share_permissions=True,
        )
    ]


def commitment_rows(account, end_date):
    return read_records(
        COMMITMENT,
        {
            "company": account.company,
            "customer": account.customer,
            "recovery_account": account.name,
            "commitment_status": ["in", list(service.ACTIVE_STATUSES)],
            "promised_date": ["<=", end_date],
        },
        [
            "name", "promised_date", "promised_amount",
            "received_amount", "remaining_amount",
            "commitment_status", "recurring_agreement",
        ],
    )


def add_commitments(account, start, end):
    forecast = []
    overdue = []

    for row in commitment_rows(account, end):
        promised = money(row.promised_amount)
        received = money(row.received_amount or 0)
        remaining = money(row.remaining_amount or 0)

        if promised != received + remaining or remaining <= ZERO:
            frappe.throw("Commitment balance requires review.")

        due = getdate(row.promised_date)

        item = {
            "customer": account.customer,
            "recovery_account": account.name,
            "assigned_user": account.assigned_user,
            "date": str(due),
            "source": COMMITMENT,
            "reference": row.name,
            "amount": float(remaining),
            "category": "Committed",
        }

        if due < start:
            overdue.append(item)
        elif due <= end:
            forecast.append(item)

    return forecast, overdue


def add_recurring(account, start, end):
    parents = read_records(
        AGREEMENT,
        {
            "company": account.company,
            "customer": account.customer,
            "recovery_account": account.name,
            "agreement_status": "Active",
        },
        ["name"],
    )

    forecast = []
    overdue = []

    for row in parents:
        parent = frappe.get_doc(AGREEMENT, row.name)
        parent.check_permission("read")

        snapshot = agreements.verify_snapshot(parent)

        history = generation.reconcile(parent, lock=False)

        generated = cint(history["generated_count"])

        schedule = snapshot["schedule"]["installments"]

        for installment in schedule[generated:]:
            due = getdate(installment["due_date"])

            if due > end:
                continue

            amount = money(installment["expected_amount"])

            item = {
                "customer": account.customer,
                "recovery_account": account.name,
                "assigned_user": account.assigned_user,
                "date": str(due),
                "source": AGREEMENT,
                "reference": parent.name,
                "installment_number": installment["installment_number"],
                "amount": float(amount),
                "category": "Scheduled",
            }

            if due < start:
                overdue.append(item)
            else:
                forecast.append(item)

    return forecast, overdue


def actual_receipts(settings, customers, start, end):
    if not customers:
        return []

    end = min(end, getdate(today()))

    if start > end:
        return []

    rows = read_records(
        PAYMENT,
        {
            "company": settings.company,
            "party_type": "Customer",
            "party": ["in", customers],
            "payment_type": "Receive",
            "docstatus": 1,
            "is_opening": "No",
            "paid_from": settings.receivable_account,
            "posting_date": ["between", [start, end]],
        },
        [
            "name", "party", "posting_date",
            "base_received_amount",
        ],
    )

    return [
        {
            "reference": row.name,
            "customer": row.party,
            "date": str(getdate(row.posting_date)),
            "amount": float(money(row.base_received_amount)),
        }
        for row in rows
        if money(row.base_received_amount) > ZERO
    ]


def calculate(settings, days=30, customer=None, preview=False):
    currency = check_access(settings)

    if not preview and not settings.get("enable_forecasting"):
        return {
            "status": "DISABLED",
            "currency": currency,
            "accounting_writes": 0,
        }

    days = cint(days)

    if not 1 <= days <= 90:
        frappe.throw("Forecast horizon must be 1 to 90 days.")

    start = getdate(today())
    end = start + timedelta(days=days - 1)

    accounts = permitted_accounts(settings, customer)

    forecast = []
    overdue = []

    customers = set()

    for account in accounts:
        if account.customer in customers:
            frappe.throw("Duplicate recovery accounts require review.")

        customers.add(account.customer)

        committed, backlog = add_commitments(account, start, end)

        forecast.extend(committed)
        overdue.extend(backlog)

        if settings.get("enable_recurring_forecast"):
            scheduled, missed = add_recurring(account, start, end)

            forecast.extend(scheduled)
            overdue.extend(missed)

    receipts = actual_receipts(
        settings, sorted(customers), start, end
    )

    daily = defaultdict(
        lambda: {
            "committed": ZERO,
            "scheduled": ZERO,
            "actual": ZERO,
        }
    )

    for index in range(days):
        daily[str(start + timedelta(days=index))]

    for row in forecast:
        category = row["category"].lower()
        daily[row["date"]][category] += money(row["amount"])

    for row in receipts:
        daily[row["date"]]["actual"] += money(row["amount"])

    daily_rows = []

    for date, row in sorted(daily.items()):
        daily_rows.append({
            "date": date,
            "committed": float(row["committed"]),
            "scheduled": float(row["scheduled"]),
            "gross_expected": float(
                row["committed"] + row["scheduled"]
            ),
            "actual": float(row["actual"]),
        })

    return {
        "status": "PREVIEW" if preview else "READY",
        "company": settings.company,
        "currency": currency,
        "from_date": str(start),
        "to_date": str(end),
        "customers": len(customers),
        "summary": {
            "committed": float(sum(
                (money(r["amount"]) for r in forecast
                 if r["category"] == "Committed"), ZERO
            )),
            "scheduled": float(sum(
                (money(r["amount"]) for r in forecast
                 if r["category"] == "Scheduled"), ZERO
            )),
            "gross_expected": float(sum(
                (money(r["amount"]) for r in forecast), ZERO
            )),
            "overdue_backlog": float(sum(
                (money(r["amount"]) for r in overdue), ZERO
            )),
            "actual_receipts": float(sum(
                (money(r["amount"]) for r in receipts), ZERO
            )),
        },
        "daily": daily_rows,
        "forecast": forecast,
        "overdue": overdue,
        "receipts": receipts,
        "accounting_writes": 0,
        "forecast_basis": "Gross outstanding promises and scheduled installments",
    }
