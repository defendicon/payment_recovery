import frappe

from frappe.utils import flt, today, getdate

from payment_recovery.recovery import get_settings

from payment_recovery.security.policies import can

from payment_recovery.notifications import (
    TODO_MARKER,
    get_recipient,
    get_reminder_slot,
    build_reminder,
    send_reminder,
    sync_todo,
)

ACCOUNT = "Customer Recovery Account"


def eligible_officer(user, company):

    if not user or user in (
        "Guest", "Administrator"
    ):
        return False

    details = frappe.db.get_value(
        "User",
        user,
        ["enabled", "user_type"],
        as_dict=True,
    )

    if (
        not details
        or not details.enabled
        or details.user_type != "System User"
    ):
        return False

    if not can("record_followup", user):
        return False

    if not frappe.has_permission(
        "Company",
        "read",
        doc=company,
        user=user,
    ):
        return False

    return bool(
        frappe.has_permission(
            ACCOUNT,
            "read",
            user=user,
        )
    )


def restrict_preview(preview, allowed_names):

    allowed_names = set(allowed_names)

    result = dict(preview)

    rows = [
        row for row in preview["customers"]
        if row["name"] in allowed_names
    ]

    result["customers"] = rows

    result["due_customers"] = len(rows)

    result["outstanding"] = flt(
        sum(
            flt(row.get("outstanding_balance"))
            for row in rows
        ),
        2,
    )

    result["high_priority"] = sum(
        row.get("priority") in (
            "High", "Critical"
        )
        for row in rows
    )

    result["missed_followups"] = sum(
        bool(row.get("next_followup_date"))
        and getdate(row["next_followup_date"])
            < getdate(today())
        for row in rows
    )

    return result


def send_assignment_exception(
    settings,
    preview,
    unassigned,
    unavailable,
    dry_run=True,
):

    if not preview.get("slot"):
        return "NO REMINDER SLOT"

    if not unassigned and not unavailable:
        return "NO ASSIGNMENT EXCEPTIONS"

    subject = (
        "Payment Recovery | "
        + str(preview["date"])
        + " | "
        + str(preview["slot"])
        + " | Assignment Exceptions"
    )

    if frappe.db.exists(
        "Notification Log",
        {
            "for_user": preview["recipient"],
            "subject": subject,
        },
    ):
        return "ALREADY NOTIFIED"

    if dry_run:
        return "WOULD CREATE EXCEPTION ALERT"

    content = (
        "<p>Recovery accounts require assignment review.</p>"
        f"<p>Unassigned due customers: {int(unassigned)}</p>"
        f"<p>Due customers with unavailable or "
        f"unauthorized officers: {int(unavailable)}</p>"
        '<p><a href="/app/recovery-assignment-manager">'
        "Open Recovery Assignment Manager</a></p>"
    )

    frappe.get_doc({
        "doctype": "Notification Log",
        "type": "Alert",
        "subject": subject,
        "email_content": content,
        "for_user": preview["recipient"],
        "from_user": "Administrator",
        "read": 0,
    }).insert(ignore_permissions=True)

    return "CREATED"


def run_team_reminders(dry_run=True):

    if type(dry_run) is not bool:
        frappe.throw(
            "Invalid dry-run option."
        )

    settings = get_settings()

    if not settings.enabled:
        return {"status": "DISABLED"}

    manager = get_recipient(settings)

    if not can(
        "view_company_customers", manager
    ):
        frappe.throw(
            "Management recovery recipient "
            "must have company-wide recovery access."
        )

    if not frappe.has_permission(
        "Company",
        "read",
        doc=settings.company,
        user=manager,
    ):
        frappe.throw(
            "Management recipient has no company access."
        )

    if not dry_run:

        # Hold account locks until the surrounding
        # scheduler transaction commits.

        frappe.db.sql(
            """
            SELECT name
            FROM `tabCustomer Recovery Account`
            WHERE company = %s
            ORDER BY name
            FOR UPDATE
            """,
            (settings.company,),
        )

    accounts = frappe.get_all(
        ACCOUNT,
        filters={
            "company": settings.company,
            "recovery_status": "Active",
        },
        fields=[
            "name",
            "customer",
            "assigned_user",
        ],
        limit_page_length=0,
    )

    account_map = {
        row.name: row for row in accounts
    }

    slot = get_reminder_slot(settings)

    manager_preview = build_reminder(
        settings, manager, slot=slot
    )

    officer_names = sorted({
        row.assigned_user
        for row in accounts
        if row.assigned_user
        and row.assigned_user != manager
    })

    officer_previews = {}

    for user in officer_names:

        if not eligible_officer(
            user, settings.company
        ):
            continue

        assigned = {
            row.name
            for row in accounts
            if row.assigned_user == user
        }

        # Existing get_due_accounts uses
        # permission-aware queries as this user.

        preview = build_reminder(
            settings, user, slot=slot
        )

        officer_previews[user] = restrict_preview(
            preview, assigned
        )

    manager_due = {
        row["name"]
        for row in manager_preview["customers"]
    }

    manager_due.intersection_update(
        account_map
    )

    unassigned_due = set()
    unavailable_due = set()

    for name in manager_due:

        account = account_map[name]

        user = account.assigned_user

        if not user:

            unassigned_due.add(name)

        elif user == manager:

            continue

        elif user not in officer_previews:

            unavailable_due.add(name)

        else:

            visible = {
                row["name"]
                for row in
                officer_previews[user]["customers"]
            }

            if name not in visible:
                unavailable_due.add(name)

    previews = {
        manager: manager_preview,
        **officer_previews,
    }

    results = []

    for user, preview in previews.items():

        row = {
            "user": user,
            "mode": (
                "MANAGEMENT"
                if user == manager
                else "PERSONAL"
            ),
            "due_customers":
                preview["due_customers"],
            "outstanding":
                preview["outstanding"],
            "account_names": [
                account["name"]
                for account in preview["customers"]
            ],
        }

        if settings.enable_notifications:

            row["notification"] = send_reminder(
                settings,
                preview,
                dry_run=dry_run,
            )

        if settings.enable_todo:

            row["todo"] = sync_todo(
                settings,
                preview,
                dry_run=dry_run,
            )

        results.append(row)

    exception_alert = "DISABLED"

    if settings.enable_notifications:

        exception_alert = send_assignment_exception(
            settings,
            manager_preview,
            len(unassigned_due),
            len(unavailable_due),
            dry_run=dry_run,
        )

    stale_tasks = []

    if settings.enable_todo:

        previous_recipients = set(
            frappe.get_all(
                "ToDo",
                filters={
                    "description": TODO_MARKER,
                    "status": "Open",
                },
                pluck="allocated_to",
                limit_page_length=0,
            )
        )

        obsolete = (
            previous_recipients
            - set(previews)
        )

        for user in sorted(
            value for value in obsolete
            if value
        ):

            empty_preview = {
                "recipient": user,
                "date": today(),
                "slot": slot,
                "customers": [],
                "due_customers": 0,
                "outstanding": 0,
                "high_priority": 0,
                "missed_followups": 0,
            }

            stale_tasks.append({
                "user": user,
                "todo": sync_todo(
                    settings,
                    empty_preview,
                    dry_run=dry_run,
                ),
            })

    return {
        "status": "SUCCESS",
        "mode": (
            "PREVIEW" if dry_run else "APPLY"
        ),
        "company": settings.company,
        "management_recipient": manager,
        "personal_recipients":
            len(officer_previews),
        "unassigned_due":
            len(unassigned_due),
        "unavailable_officer_due":
            len(unavailable_due),
        "exception_alert": exception_alert,
        "recipients": results,
        "stale_tasks": stale_tasks,
    }
