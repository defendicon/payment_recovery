"""Read-only, permission-scoped recovery reporting and customer history."""
from collections import defaultdict
from datetime import datetime, time
from decimal import Decimal

import frappe
from frappe.utils import getdate, today

from payment_recovery.configuration.scope import company_endpoint
from payment_recovery.customer360.api import validate_customer, validate_pagination
from payment_recovery.customer360.ledger import validate_period
from payment_recovery.dashboard import check_access
from payment_recovery.followup import ACTIVE_STATUSES
from payment_recovery.recovery import get_settings


def readable(doctype):
    return bool(frappe.has_permission(doctype, "read", ignore_share_permissions=True))


def receipts(company):
    return {"company": company, "docstatus": 1, "party_type": "Customer", "payment_type": "Receive", "is_opening": "No"}


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def transactions(customer, kind, page=1, company=None):
    check_access()
    validate_customer(customer)
    company = get_settings().company
    page, size = validate_pagination(page, 20)
    if kind == "invoices":
        doctype = "Sales Invoice"
        filters = {"company": company, "customer": customer, "docstatus": 1}
        amount = "base_grand_total"
    elif kind == "payments":
        doctype = "Payment Entry"
        filters = {**receipts(company), "party": customer}
        amount = "base_paid_amount"
    else:
        frappe.throw("Unknown transaction type.")
    if not readable(doctype):
        frappe.throw("Transaction access denied.", frappe.PermissionError)
    rows = frappe.get_list(doctype, filters=filters, fields=["name", "posting_date", amount],
                           order_by="posting_date desc, name desc", limit_start=(page-1)*size,
                           limit_page_length=size+1)
    return {"records": [{"posting_date": r.posting_date, "voucher_no": r.name,
                         "amount": r[amount]} for r in rows[:size]], "has_next": len(rows) > size}


def totals(doctype, filters, key, field):
    result = defaultdict(Decimal)
    # Use permission-aware lists, never a raw aggregate over other officers' customers.
    offset = 0
    while True:
        rows = frappe.get_list(doctype, filters=filters, fields=["name", key, field],
                               order_by="name asc", limit_start=offset, limit_page_length=500)
        for row in rows:
            result[row[key]] += Decimal(str(row[field]))
        if len(rows) < 500:
            return result
        offset += len(rows)


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_summary(from_date, to_date, company=None):
    check_access()
    company = get_settings().company
    start, end = validate_period(from_date, to_date)
    accounts = frappe.get_list("Customer Recovery Account",
        filters={"company": company, "recovery_status": ["in", ["Active", "Settled", "On Hold"]]},
        fields=["name", "customer", "customer_name", "assigned_user", "recovery_status",
                "outstanding_balance", "next_followup_date"], order_by="customer asc", limit_page_length=0)
    can_pay = readable("Payment Entry")
    can_promise = readable("Customer Payment Commitment")
    can_follow = readable("Payment Recovery Follow-up")
    activity = defaultdict(lambda: {"followups": 0, "promises": 0})
    current = getdate(today())
    rows = []
    for offset in range(0, len(accounts), 200):
        group = accounts[offset:offset+200]
        if can_pay:
            paid = totals("Payment Entry", {**receipts(company),
                "party": ["in", [a.customer for a in group]], "posting_date": ["between", [start, end]]},
                "party", "base_paid_amount")
        if can_promise:
            promises = totals("Customer Payment Commitment", {"company": company,
                "recovery_account": ["in", [a.name for a in group]],
                "commitment_status": ["in", list(ACTIVE_STATUSES)]}, "recovery_account", "remaining_amount")
        if can_follow:
            filters = {"company": company, "recovery_account": ["in", [a.name for a in group]],
                       "followup_datetime": ["between", [datetime.combine(start, time.min),
                                                         datetime.combine(end, time.max)]]}
            position = 0
            while True:
                entries = frappe.get_list("Payment Recovery Follow-up", filters=filters,
                    fields=["name", "followup_by", "outcome"], order_by="name asc",
                    limit_start=position, limit_page_length=500)
                for entry in entries:
                    stats = activity[entry.followup_by]
                    stats["followups"] += 1
                    stats["promises"] += int(entry.outcome == "Promise to Pay")
                if len(entries) < 500:
                    break
                position += len(entries)
        for account in group:
            due = account.next_followup_date
            rows.append({
                "customer": account.customer, "name": account.customer_name or account.customer,
                "officer": account.assigned_user, "outstanding": max(0, account.outstanding_balance or 0),
                "promised": promises[account.name] if can_promise else None,
                "received": paid[account.customer] if can_pay else None,
                "missed": bool(account.recovery_status == "Active" and due and getdate(due) < current),
                "due": due if account.recovery_status == "Active" else None,
            })
    return {"rows": rows,
            "activity": [{"officer": officer, **values} for officer, values in activity.items()],
            "currency": frappe.db.get_value("Company", company, "default_currency"),
            "can_pay": can_pay, "can_promise": can_promise}
