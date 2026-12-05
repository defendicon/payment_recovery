from frappe.utils.html_utils import sanitize_html

import hashlib

from html import escape

import frappe

from frappe.utils import (
    flt,
    today,
    get_fullname,
)

from payment_recovery.recovery import get_settings

from payment_recovery.security.policies import (
    can,
    require,
)

from payment_recovery.credit.risk import (
    get_risk_overview,
)


LOCK_NAME = "payment_recovery_credit_alerts"

TODO_PREFIX = "[PR-CREDIT-RISK:"

ACTIONABLE_SEVERITIES = {
    "Critical",
    "High",
}


def get_management_recipient(settings):

    user = settings.default_recovery_user

    if not user or user in (
        "Guest", "Administrator"
    ):

        frappe.throw(
            "Configure a named management recipient."
        )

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

        frappe.throw(
            "Management recipient is unavailable."
        )

    if not can(
        "view_company_customers", user
    ):

        frappe.throw(
            "Management recipient lacks credit access."
        )

    if not frappe.has_permission(
        "Company",
        "read",
        doc=settings.company,
        user=user,
    ):

        frappe.throw(
            "Management recipient lacks company access."
        )

    return user


def make_scope_key(company):

    return hashlib.sha256(
        company.encode("utf-8")
    ).hexdigest()[:24]


def make_todo_marker(company):

    return (
        TODO_PREFIX
        + make_scope_key(company)
        + "]"
    )


def format_amount(amount, currency):

    return (
        escape(str(currency))
        + " "
        + format(flt(amount), ",.2f")
    )


def build_alert_payload(overview, recipient):

    summary = overview["summary"]

    company = overview["company"]

    currency = overview["currency"]

    actionable = [
        row
        for row in overview["customers"]
        if row["severity"]
            in ACTIONABLE_SEVERITIES
    ]

    actionable.sort(
        key=lambda row: (
            0 if row["severity"] == "Critical"
            else 1,
            -flt(row["total_credit_exposure"]),
            row["customer"],
        )
    )

    exposure = flt(
        sum(
            max(
                flt(row["total_credit_exposure"]),
                0,
            )
            for row in actionable
        ),
        2,
    )

    return {
        "company": company,
        "currency": currency,
        "recipient": recipient,
        "date": today(),
        "critical": summary["critical"],
        "high": summary["high"],
        "warning": summary["warning"],
        "review": summary["review"],
        "actionable_customers": len(actionable),
        "actionable_exposure": exposure,
        "total_risk_events":
            summary["total_risk_events"],
        "risk_counts": overview["risk_counts"],
        "priority_customers": actionable[:10],
        "aging_summary": overview.get(
            "aging_summary"
        ),
    }


def render_alert(payload):

    currency = payload["currency"]

    parts = [
        "<h3>Credit Risk Management Summary</h3>",
        "<p><strong>Company:</strong> "
        + escape(payload["company"])
        + "</p>",
        "<p><strong>Critical customers:</strong> "
        + str(payload["critical"])
        + "</p>",
        "<p><strong>High-risk customers:</strong> "
        + str(payload["high"])
        + "</p>",
        "<p><strong>Warning customers:</strong> "
        + str(payload["warning"])
        + "</p>",
        "<p><strong>Review customers:</strong> "
        + str(payload["review"])
        + "</p>",
        "<p><strong>Actionable exposure:</strong> "
        + format_amount(
            payload["actionable_exposure"],
            currency,
        )
        + "</p>",
        "<p><strong>Detected conditions:</strong> "
        + str(payload["total_risk_events"])
        + "</p>",
        "<h4>Risk Breakdown</h4>",
        "<ul>",
    ]

    for code, count in sorted(
        payload["risk_counts"].items()
    ):

        parts.append(
            "<li>"
            + escape(
                code.replace("_", " ").title()
            )
            + ": "
            + str(int(count))
            + "</li>"
        )

    parts.extend([
        "</ul>",
        "<h4>Priority Customers</h4>",
        "<ol>",
    ])

    for row in payload["priority_customers"]:

        parts.append(
            "<li>"
            + escape(row["customer_name"])
            + " — "
            + format_amount(
                row["total_credit_exposure"],
                currency,
            )
            + " — "
            + escape(row["severity"])
            + "</li>"
        )

    parts.append("</ol>")

    aging = payload.get("aging_summary")

    if aging is not None:

        parts.extend([
            "<h4>Receivable Aging Intelligence</h4>",
            "<p>Verified current aging conditions: "
            + str(aging["open_conditions"])
            + "</p>",
            "<p>Collectible overdue: "
            + format_amount(
                aging["collectible_overdue"],
                currency,
            )
            + "</p>",
            "<p>Unallocated credits: "
            + format_amount(
                aging["unallocated_credit_amount"],
                currency,
            )
            + "</p>",
            "<p>Zero-net accounts: "
            + str(aging["zero_net_customers"])
            + "</p>",
            "<p>Accounting review customers: "
            + str(
                aging["accounting_review_customers"]
            )
            + "</p>",
            "<p>Stored conditions awaiting health/recency review: "
            + str(max(0, aging.get('stored_open_conditions', aging['open_conditions']) - aging['open_conditions']))
            + "</p>",
            "<p>Aging values include only verified recent "
            "assessments. Accounting credits "
            "are not additional recovery demands.</p>",
        ])

    parts.extend([
        '<p><a href="/app/credit-management-center">'
        "Open Credit Management Center</a></p>",
        "<p>This monitoring alert does not change sales policy. "
        "Existing company sales enforcement still applies.</p>",
    ])

    return "".join(parts)


def notification_subject(payload):

    return (
        "Credit Risk | "
        + make_scope_key(payload["company"])
        + " | "
        + payload["date"]
        + " | Management Summary"
    )


def send_credit_notification(
    payload,
    dry_run=True,
):

    if not payload["actionable_customers"]:

        return "ASSESSMENT REVIEW REQUIRED" if aging_review_pending(payload) else "NO ACTIONABLE RISKS"

    subject = notification_subject(payload)

    existing = frappe.db.exists(
        "Notification Log",
        {
            "for_user": payload["recipient"],
            "subject": subject,
        },
    )

    if existing:

        return "ALREADY SENT"

    if dry_run:

        return "WOULD CREATE"

    frappe.get_doc({
        "doctype": "Notification Log",
        "type": "Alert",
        "subject": subject,
        "email_content": render_alert(payload),
        "for_user": payload["recipient"],
        "from_user": "Administrator",
        "read": 0,
    }).insert(ignore_permissions=True)

    return "CREATED"


def build_todo_description(payload):

    marker = make_todo_marker(
        payload["company"]
    )

    # Credit ToDo HTML Normalization
    return sanitize_html(
        marker
        + "<br>"
        + render_alert(payload)
    )


def get_open_tasks(company, recipient):

    marker = make_todo_marker(company)

    return frappe.get_all(
        "ToDo",
        filters={
            "allocated_to": recipient,
            "status": "Open",
            "description": [
                "like", marker + "%"
            ],
        },
        fields=[
            "name",
            "description",
            "date",
            "priority",
        ],
        order_by="creation asc",
        limit_page_length=0,
    )


def aging_review_pending(payload):
    summary = payload.get('aging_summary') or {}
    return summary.get('stored_open_conditions', 0) > summary.get('open_conditions', 0)


def sync_credit_todo(
    payload,
    dry_run=True,
):

    tasks = get_open_tasks(
        payload["company"],
        payload["recipient"],
    )

    if not payload["actionable_customers"]:

        if aging_review_pending(payload):
            # Missing assessment is not settlement. Preserve existing review work.
            return "ASSESSMENT REVIEW REQUIRED"

        if not tasks:

            return "NO OPEN TASK"

        if dry_run:

            return "WOULD CLOSE"

        for task in tasks:

            frappe.db.set_value(
                "ToDo",
                task.name,
                "status",
                "Closed",
            )

        return "CLOSED"

    description = build_todo_description(
        payload
    )

    priority = "High"

    if not tasks:

        if dry_run:

            return "WOULD CREATE"

        frappe.get_doc({
            "doctype": "ToDo",
            "description": description,
            "allocated_to": payload["recipient"],
            "assigned_by": "Administrator",
            "status": "Open",
            "priority": priority,
            "date": payload["date"],
        }).insert(ignore_permissions=True)

        return "CREATED"

    task = tasks[0]

    needs_update = (
        task.description != description
        or str(task.date) != payload["date"]
        or task.priority != priority
    )

    duplicates = tasks[1:]

    if not needs_update and not duplicates:

        return "UNCHANGED"

    if dry_run:

        return "WOULD UPDATE"

    if needs_update:

        frappe.db.set_value(
            "ToDo",
            task.name,
            {
                "description": description,
                "date": payload["date"],
                "priority": priority,
            },
        )

    for duplicate in duplicates:

        frappe.db.set_value(
            "ToDo",
            duplicate.name,
            "status",
            "Closed",
        )

    return "UPDATED"


def run_credit_alerts(dry_run=True):

    """
    Internal operation.

    Caller must hold LOCK_NAME across apply
    and transaction commit or rollback.

    This function never commits the transaction.
    """

    if type(dry_run) is not bool:

        frappe.throw("Invalid dry-run option.")

    require("manage_automation")

    settings = get_settings()

    if not settings.enable_credit_automation:

        return {"status": "DISABLED"}

    recipient = get_management_recipient(
        settings
    )

    original_user = frappe.session.user

    try:

        # Build the financial summary under the
        # recipient's own document permissions.

        frappe.set_user(recipient)

        overview = get_risk_overview()

        # PR AGING REPORTING V1

        if settings.enable_aging_risk:

            from payment_recovery.credit.aging_reporting import (
                merge_alert_overview,
            )

            overview = merge_alert_overview(
                overview
            )

    finally:

        frappe.set_user(original_user)

    payload = build_alert_payload(
        overview, recipient
    )

    notification = "DISABLED"

    todo = "DISABLED"

    if settings.enable_credit_notifications:

        notification = send_credit_notification(
            payload,
            dry_run=dry_run,
        )

    if settings.enable_credit_todo:

        todo = sync_credit_todo(
            payload,
            dry_run=dry_run,
        )

    obsolete_cleanup = {
        "status": "DISABLED",
        "obsolete_tasks": 0,
        "closed_tasks": 0,
    }

    if settings.enable_credit_todo:

        obsolete_cleanup = cleanup_obsolete_tasks(
            settings.company,
            recipient,
            dry_run=dry_run,
        )

    return {
        "status": "SUCCESS",
        "obsolete_cleanup": obsolete_cleanup,
        "mode": (
            "PREVIEW" if dry_run else "APPLY"
        ),
        "company": settings.company,
        "recipient": recipient,
        "summary": {
            "critical": payload["critical"],
            "high": payload["high"],
            "warning": payload["warning"],
            "review": payload["review"],
            "actionable_customers":
                payload["actionable_customers"],
            "actionable_exposure":
                payload["actionable_exposure"],
            "total_risk_events":
                payload["total_risk_events"],
            "aging_summary":
                payload.get("aging_summary"),
        },
        "notification": notification,
        "todo": todo,
        "sales_blocking_enabled": False,
    }


# Obsolete Credit Recipient Cleanup

def cleanup_obsolete_tasks(
    company,
    current_recipient,
    dry_run=True,
):

    if type(dry_run) is not bool:

        frappe.throw("Invalid dry-run option.")

    require("manage_automation")

    settings = get_settings()

    if company != settings.company:

        frappe.throw(
            "Credit company mismatch.",
            frappe.PermissionError,
        )

    if current_recipient != get_management_recipient(
        settings
    ):

        frappe.throw(
            "Management recipient mismatch."
        )

    marker = make_todo_marker(company)

    tasks = frappe.get_all(
        "ToDo",
        filters={
            "status": "Open",
            "description": [
                "like", marker + "%"
            ],
        },
        fields=[
            "name",
            "allocated_to",
            "description",
        ],
        limit_page_length=0,
    )

    obsolete = [
        task for task in tasks
        if task.allocated_to != current_recipient
        and (task.description or "").startswith(marker)
    ]

    if not dry_run:

        for task in obsolete:

            frappe.db.set_value(
                "ToDo",
                task.name,
                "status",
                "Closed",
            )

    return {
        "mode": (
            "PREVIEW" if dry_run else "APPLY"
        ),
        "obsolete_tasks": len(obsolete),
        "closed_tasks": (
            0 if dry_run else len(obsolete)
        ),
        "current_recipient_preserved": True,
    }
