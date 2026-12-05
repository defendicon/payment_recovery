from payment_recovery.security.policies import require, require_account
from payment_recovery.configuration.scope import company_endpoint
import frappe
from frappe.utils import (
    flt, today, getdate, now_datetime
)
from payment_recovery.recovery import (
    get_settings,
    get_customer_balance,
    get_exclusion_reason,
)

ACCOUNT = "Customer Recovery Account"
FOLLOWUP = "Payment Recovery Follow-up"
COMMITMENT = "Customer Payment Commitment"

ACTIVE_STATUSES = (
    "Upcoming",
    "Due Today",
    "Partially Paid",
    "Broken Promise",
    "Partially Paid - Overdue",
)

OUTCOMES = (
    "Promise to Pay",
    "No Response",
    "Call Again Later",
    "Payment Refused",
    "Payment Dispute",
    "Payment Received",
    "Other",
)

METHODS = (
    "Phone Call",
    "WhatsApp",
    "Visit",
    "SMS",
    "Other",
)


def check_access():
    require("record_followup")


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def record_followup(
    recovery_account,
    contact_method,
    outcome,
    next_followup_date,
    remarks,
    promised_amount=0,
    promised_date=None,
    company=None,
):

    check_access()

    settings = get_settings()

    account = frappe.get_doc(
        ACCOUNT, recovery_account
    )

    require_account(
        account, "record_followup"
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

    frappe.db.sql("""
        SELECT name
        FROM `tabCustomer Recovery Account`
        WHERE name = %s
        FOR UPDATE
    """, (account.name,))

    account = frappe.get_doc(
        ACCOUNT, account.name, for_update=True
    )

    require_account(
        account, "record_followup"
    )

    if account.recovery_status != "Active":
        frappe.throw(
            "Recovery account is not active."
        )

    live_row = get_customer_balance(
        settings,
        account.customer,
        lock=True,
    )

    if not live_row:
        frappe.throw("No matching ledger balance.")

    live_balance = flt(live_row.outstanding, 2)

    if (
        live_balance <= 0.01
        or live_balance < flt(settings.minimum_balance)
        or get_exclusion_reason(live_row, settings)
    ):
        frappe.throw(
            "Customer is no longer eligible for recovery."
        )

    if contact_method not in METHODS:
        frappe.throw("Invalid contact method.")

    if outcome not in OUTCOMES:
        frappe.throw("Invalid customer response.")

    remarks = str(remarks or "").strip()

    if not remarks:
        frappe.throw("Enter conversation remarks.")

    if len(remarks) > 4000:
        frappe.throw("Remarks are too long.")

    current_date = getdate(today())

    if not next_followup_date:
        frappe.throw("Select next follow-up date.")

    next_date = getdate(next_followup_date)

    if next_date < current_date:
        frappe.throw(
            "Next follow-up cannot be in the past."
        )

    amount = flt(promised_amount, 2)
    commitment = None

    if outcome == "Promise to Pay":

        require_account(
            account, "create_commitment"
        )

        if amount <= 0:
            frappe.throw(
                "Promised amount must be positive."
            )

        if amount > live_balance:
            frappe.throw(
                "Promised amount exceeds live outstanding."
            )

        if not promised_date:
            frappe.throw("Select promised payment date.")

        promised_date = getdate(promised_date)

        if promised_date < current_date:
            frappe.throw(
                "Promised payment date cannot be in the past."
            )

        if next_date > promised_date:
            frappe.throw(
                "Follow-up must not be later than promised date."
            )

        from payment_recovery.commitments.agreements import (
            reserved_agreements,
        )

        agreements = reserved_agreements(
            account,
            lock=True,
        )

        if agreements:
            frappe.throw(
                "An existing recurring agreement requires "
                "the advanced commitment service."
            )

        from payment_recovery.commitments.service import (
            get_active_commitments,
        )

        active = get_active_commitments(
            account,
            lock=True,
        )

        if active:
            frappe.throw(
                "An active payment commitment already exists. "
                "Review the existing commitment first."
            )

    else:
        amount = 0
        promised_date = None

    timestamp = now_datetime()

    followup = frappe.get_doc({
        "doctype": FOLLOWUP,
        "recovery_account": account.name,
        "company": account.company,
        "customer": account.customer,
        "followup_datetime": timestamp,
        "followup_by": frappe.session.user,
        "contact_method": contact_method,
        "outcome": outcome,
        "promised_amount": amount,
        "promised_date": promised_date,
        "next_followup_date": next_date,
        "remarks": remarks,
    })

    followup.insert(ignore_permissions=True)

    if outcome == "Promise to Pay":

        commitment = frappe.get_doc({
            "doctype": COMMITMENT,
            "recovery_account": account.name,
            "company": account.company,
            "customer": account.customer,
            "commitment_datetime": timestamp,
            "commitment_date": today(),
            "promised_date": promised_date,
            "promised_amount": amount,
            "received_amount": 0,
            "remaining_amount": amount,
            "commitment_status": (
                "Due Today"
                if promised_date == current_date
                else "Upcoming"
            ),
            "assigned_user": (
                account.assigned_user
                or frappe.session.user
            ),
            "source_followup": followup.name,
            "remarks": remarks,
        })

        from payment_recovery.commitments.service import (
            insert_authorized,
        )

        commitment.commitment_type = "Legacy"

        insert_authorized(commitment)

    updates = {
        "last_followup_date": timestamp,
        "next_followup_date": next_date,
        "last_response": outcome,
    }

    if outcome in (
        "Payment Refused",
        "Payment Dispute"
    ):
        updates["priority"] = "Critical"

    account.update(updates)
    account.save(ignore_permissions=True)

    return {
        "followup": followup.name,
        "commitment": (
            commitment.name if commitment else None
        ),
        "next_followup_date": str(next_date),
        "outcome": outcome,
        "live_outstanding": live_balance,
    }
