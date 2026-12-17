"""Read checks shared by customer ledger and transaction history."""
import frappe

from payment_recovery.dashboard import check_access as dashboard_access
from payment_recovery.recovery import get_settings
from payment_recovery.security.policies import require_account


def deny():
    frappe.throw("Customer ledger access denied.", frappe.PermissionError)


def check_access():
    dashboard_access()
    return get_settings()


def validate_customer(customer):
    if not isinstance(customer, str) or not customer or len(customer) > 140:
        deny()
    account = frappe.db.get_value("Customer Recovery Account",
        {"company": get_settings().company, "customer": customer}, "name")
    if not account:
        deny()
    doc = frappe.get_doc("Customer Recovery Account", account)
    require_account(doc, "view_dashboard")
    doc.check_permission("read")


def validate_pagination(page, page_size):
    if not all(str(v).isascii() and str(v).isdigit() and len(str(v)) <= 6 for v in (page, page_size)):
        deny()
    if not 1 <= int(page) <= 100000 or not 1 <= int(page_size) <= 100:
        deny()
    return int(page), int(page_size)


def pagination(rows, page, page_size):

    total = len(rows)

    start = (page - 1) * page_size

    return {
        "records": rows[start:start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (
            total + page_size - 1
        ) // page_size,
        "has_next": start + page_size < total,
        "has_previous": page > 1,
    }
