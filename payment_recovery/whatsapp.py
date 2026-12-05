from payment_recovery.security.policies import require, require_account
import re
from payment_recovery.configuration.scope import company_endpoint
import frappe

from frappe.utils import flt
from payment_recovery.recovery import (
    get_settings,
    get_customer_balances,
    get_exclusion_reason,
)


def normalize_mobile(value):

    value = str(value or "").strip()

    if not re.fullmatch(r"[+0-9()\s-]+", value):
        return None

    digits = re.sub(r"\D", "", value)

    if digits.startswith("0092"):
        digits = digits[2:]

    elif digits.startswith("03") and len(digits) == 11:
        digits = "92" + digits[1:]

    elif digits.startswith("3") and len(digits) == 10:
        digits = "92" + digits

    if re.fullmatch(r"923[0-9]{9}", digits):
        return digits

    return None


@frappe.whitelist()
@company_endpoint()
def get_whatsapp_data(recovery_account, company=None):

    require("whatsapp_reminder")

    settings = get_settings()

    account = frappe.get_doc(
        "Customer Recovery Account",
        recovery_account
    )

    require_account(
        account, "whatsapp_reminder"
    )

    account.check_permission("read")

    if account.company != settings.company:
        frappe.throw("Invalid recovery company.")

    if not frappe.has_permission(
        "Company", "read", doc=account.company
    ):
        frappe.throw(
            "Company access denied.",
            frappe.PermissionError
        )

    if account.recovery_status != "Active":
        frappe.throw("Recovery account is not active.")

    customer = frappe.get_doc(
        "Customer", account.customer
    )

    customer.check_permission("read")

    live = next(
        (
            row for row in get_customer_balances(settings)
            if row.customer == account.customer
        ),
        None,
    )

    if not live or get_exclusion_reason(live, settings):
        frappe.throw("Customer is not eligible for recovery.")

    balance = flt(live.outstanding, 2)

    if balance <= 0.01:
        frappe.throw("Customer has no outstanding balance.")

    if balance < flt(settings.minimum_balance):
        frappe.throw("Balance is below recovery minimum.")

    numbers = []

    for field in (
        "mobile_no",
        "custom_secondary_mobile_number",
    ):

        mobile = normalize_mobile(
            customer.get(field)
        )

        if mobile and mobile not in numbers:
            numbers.append(mobile)

    commitments = frappe.get_list(
        "Customer Payment Commitment",
        filters={
            "recovery_account": account.name,
            "company": settings.company,
            "customer": account.customer,
            "commitment_status": ["in", [
                "Upcoming",
                "Due Today",
                "Partially Paid",
                "Broken Promise",
                "Partially Paid - Overdue",
            ]],
        },
        fields=[
            "name",
            "promised_amount",
            "promised_date",
            "received_amount",
            "remaining_amount",
            "commitment_status",
        ],
        order_by="creation desc",
        limit_page_length=2,
    )

    commitment = (
        commitments[0]
        if len(commitments) == 1
        else None
    )

    return {
        "customer_name": customer.customer_name,
        "company": account.company,
        "outstanding": balance,
        "mobile_numbers": numbers,
        "commitment": commitment,
        "payment_matching_enabled": bool(
            settings.enable_payment_matching
        ),
    }
