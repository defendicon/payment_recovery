from payment_recovery.security.policies import can
import frappe

from frappe.utils import (
    flt, today, now_datetime, getdate
)
from datetime import time
from html import escape

from payment_recovery.recovery import get_settings

TODO_MARKER = "[Payment Recovery] Pending customer follow-ups"


def get_recipient(settings):

    user = settings.default_recovery_user

    if not user or user in ("Guest", "Administrator"):
        frappe.throw(
            "Select an enabled recovery officer in Settings."
        )

    enabled = frappe.db.get_value(
        "User", user, "enabled"
    )

    if not enabled:
        frappe.throw("Recovery officer is disabled.")

    if not can("record_followup", user):
        frappe.throw("Recovery officer lacks required role.")

    return user


def get_due_accounts(settings, user):

    original_user = frappe.session.user

    try:

        frappe.set_user(user)

        if not frappe.has_permission(
            "Company", "read", doc=settings.company
        ):
            frappe.throw("Company access denied.")

        rows = frappe.get_list(
            "Customer Recovery Account",
            filters={
                "company": settings.company,
                "recovery_status": "Active",
                "outstanding_balance": [
                    ">=", max(0.01, flt(
                        settings.minimum_balance
                    ))
                ],
                "next_followup_date": [
                    "<=", today()
                ],
            },
            fields=[
                "name",
                "customer_name",
                "outstanding_balance",
                "next_followup_date",
                "priority",
            ],
            order_by="outstanding_balance desc",
            limit_page_length=0,
        )

        return rows

    finally:

        frappe.set_user(original_user)


def get_reminder_slot(settings, current=None):

    current = current or now_datetime()

    slots = [
        ("Morning", settings.morning_reminder),
        ("Afternoon", settings.afternoon_reminder),
        ("Evening", settings.evening_reminder),
    ]

    available = []

    for label, value in slots:

        if not value:
            continue

        parts = str(value).split(":")

        configured = time(
            int(parts[0]),
            int(parts[1])
        )

        if current.time() >= configured:
            available.append((configured, label))

    if not available:
        return None

    return max(available)[1]


def build_reminder(settings, user, slot=None):

    rows = get_due_accounts(settings, user)

    total = flt(sum(
        flt(r.outstanding_balance)
        for r in rows
    ), 2)

    high = sum(
        1 for r in rows
        if r.priority in ("High", "Critical")
    )

    missed = sum(
        1 for r in rows
        if getdate(r.next_followup_date) < getdate(today())
    )

    slot = slot or get_reminder_slot(settings)

    return {
        "recipient": user,
        "date": today(),
        "slot": slot,
        "due_customers": len(rows),
        "outstanding": total,
        "high_priority": high,
        "missed_followups": missed,
        "customers": rows,
    }


def send_reminder(settings, preview, dry_run=True):

    if not preview["slot"]:
        return "NO REMINDER SLOT"

    if not preview["due_customers"]:
        return "NO PENDING FOLLOW-UPS"

    user = preview["recipient"]

    subject = (
        f"Payment Recovery | {preview['date']} | "
        f"{preview['slot']}"
    )

    existing = frappe.db.exists(
        "Notification Log",
        {
            "for_user": user,
            "subject": subject,
        },
    )

    if existing:
        return "ALREADY SENT"

    if dry_run:
        return "WOULD SEND"

    if not frappe.db.exists(
        "Notification Type", "Alert"
    ):
        frappe.throw(
            "Notification Type Alert is unavailable."
        )

    lines = []

    for row in preview["customers"][:20]:

        name = escape(str(row.customer_name))
        balance = flt(row.outstanding_balance)

        lines.append(
            f"<li>{name}: {balance:,.2f}</li>"
        )

    message = (
        "<p>Pending recovery follow-ups:</p>"
        f"<p>Customers: {preview['due_customers']}"
        f"<br>Outstanding: {preview['outstanding']:,.2f}"
        f"<br>High priority: {preview['high_priority']}"
        f"<br>Missed follow-ups: {preview['missed_followups']}"
        "</p><ul>"
        + "".join(lines)
        + "</ul>"
        '<p><a href="/desk/payment-recovery/payment-recovery-center">'
        'Open Payment Recovery Center</a></p>'
    )

    frappe.get_doc({
        "doctype": "Notification Log",
        "type": "Alert",
        "subject": subject,
        "email_content": message,
        "for_user": user,
        "from_user": "Administrator",
        "link": "/desk/payment-recovery/payment-recovery-center",
        "read": 0,
    }).insert(ignore_permissions=True)

    return "CREATED"


def sync_todo(settings, preview, dry_run=True):

    user = preview["recipient"]

    existing = frappe.db.get_value(
        "ToDo",
        {
            "allocated_to": user,
            "description": TODO_MARKER,
            "status": "Open",
        },
        "name",
    )

    if not preview["due_customers"]:

        if existing and not dry_run:

            doc = frappe.get_doc("ToDo", existing)
            doc.status = "Closed"
            doc.save(ignore_permissions=True)

        return (
            "WOULD CLOSE" if existing and dry_run
            else "CLOSED" if existing
            else "NO PENDING TASK"
        )

    if existing:

        doc = frappe.get_doc("ToDo", existing)

        if not doc.date or getdate(doc.date) != getdate(today()):

            if dry_run:
                return "WOULD UPDATE TASK DATE"

            doc.date = today()
            doc.save(ignore_permissions=True)

            return "TASK DATE UPDATED"

        return "EXISTING TASK PRESERVED"

    if dry_run:
        return "WOULD CREATE"

    frappe.get_doc({
        "doctype": "ToDo",
        "allocated_to": user,
        "assigned_by": "Administrator",
        "description": TODO_MARKER,
        "priority": "High",
        "status": "Open",
        "date": today(),
    }).insert(ignore_permissions=True)

    return "CREATED"
