import frappe

from frappe.utils import (
    today,
    getdate,
    now_datetime,
)

from payment_recovery.security.policies import require

from payment_recovery.credit.exposure import (
    check_credit_access,
    calculate_customer_exposure,
)

from payment_recovery.credit.approval import (
    validate_reason,
    validate_customer,
    lock_customer,
)

REQUEST = "Credit Hold Request"

HOLD_REASONS = {
    "Overdue Payments",
    "Broken Payment Commitment",
    "Credit Limit Exceeded",
    "Payment Dispute",
    "Management Decision",
    "Other",
}

RELEASE_REASONS = {
    "Payment Received",
    "Settlement Agreement",
    "Management Decision",
    "Other",
}


def get_latest_decision(
    customer,
    company,
    locked=False,
):

    query = """
        SELECT
            name,
            requested_action,
            reason_category,
            request_reason,
            review_date,
            decided_by,
            decided_on
        FROM `tabCredit Hold Request`
        WHERE company = %s
            AND customer = %s
            AND request_status = 'Approved'
        ORDER BY decided_on DESC, name DESC
        LIMIT 1
    """

    if locked:
        query += " FOR UPDATE"

    rows = frappe.db.sql(
        query,
        (company, customer),
        as_dict=True,
    )

    return rows[0] if rows else None


def is_held(latest):

    return bool(
        latest
        and latest.requested_action == "Hold"
    )


def resolve_hold_status(latest, as_of=None):

    current = getdate(as_of or today())

    held = is_held(latest)

    review_date = (
        latest.review_date
        if held else None
    )

    return {
        "credit_hold": held,
        "hold_status": (
            "On Hold" if held else "Not Held"
        ),
        "decision_reference": (
            latest.name if latest else None
        ),
        "reason_category": (
            latest.reason_category
            if held else None
        ),
        "hold_reason": (
            latest.request_reason
            if held else None
        ),
        "review_date": review_date,
        "review_due": bool(
            review_date
            and getdate(review_date) <= current
        ),
        "last_decided_by": (
            latest.decided_by
            if latest else None
        ),
        "last_decided_on": (
            latest.decided_on
            if latest else None
        ),
        "enforcement_mode": "Monitoring",
    }


def get_hold_status(customer):

    settings = check_credit_access()

    frappe.get_doc(
        "Customer", customer
    ).check_permission("read")

    latest = get_latest_decision(
        customer,
        settings.company,
    )

    return {
        "customer": customer,
        "company": settings.company,
        **resolve_hold_status(latest),
    }


def validate_action(
    action,
    category,
    review_date=None,
):

    if action not in ("Hold", "Release"):

        frappe.throw("Invalid credit hold action.")

    categories = (
        HOLD_REASONS
        if action == "Hold"
        else RELEASE_REASONS
    )

    if category not in categories:

        frappe.throw(
            "Invalid reason category for this action."
        )

    if action == "Release":

        if review_date:
            frappe.throw(
                "Release cannot have a hold review date."
            )

        return None

    if not review_date:

        frappe.throw(
            "Credit hold review date is required."
        )

    try:

        review = getdate(review_date)

    except Exception:

        frappe.throw("Invalid review date.")

    if review < getdate(today()):

        frappe.throw(
            "Review date cannot be in the past."
        )

    return review


def validate_transition(action, latest):

    held = is_held(latest)

    if action == "Hold" and held:

        frappe.throw(
            "Customer is already on credit hold."
        )

    if action == "Release" and not held:

        frappe.throw(
            "Customer is not on credit hold."
        )


def create_hold_request(
    customer,
    action,
    category,
    reason,
    review_date=None,
):

    settings = check_credit_access()

    require("assign_customers")

    reason = validate_reason(reason)

    review = validate_action(
        action, category, review_date
    )

    frappe.get_doc(
        "Customer", customer
    ).check_permission("read")

    lock_customer(customer)

    # A release remains possible if a previously
    # held customer later becomes disabled or excluded.

    if action == "Hold":

        validate_customer(
            customer, settings
        )

    latest = get_latest_decision(
        customer,
        settings.company,
        locked=True,
    )

    validate_transition(action, latest)

    pending = frappe.db.sql(
        """
        SELECT name
        FROM `tabCredit Hold Request`
        WHERE company = %s
            AND customer = %s
            AND request_status = 'Pending'
        FOR UPDATE
        """,
        (settings.company, customer),
    )

    if pending:

        frappe.throw(
            "A pending credit hold request already exists."
        )

    exposure = calculate_customer_exposure(
        customer,
        settings,
    )

    doc = frappe.get_doc({
        "doctype": REQUEST,
        "company": settings.company,
        "customer": customer,
        "customer_name":
            exposure["customer_name"],
        "currency": exposure["currency"],
        "requested_action": action,
        "request_status": "Pending",
        "reason_category": category,
        "request_reason": reason,
        "previous_decision": (
            latest.name if latest else None
        ),
        "previous_hold_status":
            int(is_held(latest)),
        "review_date": review,
        "financial_outstanding":
            exposure["financial_outstanding"],
        "exposure_at_request":
            exposure["total_credit_exposure"],
        "requested_by": frappe.session.user,
        "requested_on": now_datetime(),
        "enforcement_mode": "Monitoring",
    })

    doc.insert(ignore_permissions=True)

    return {
        "request": doc.name,
        "status": "Pending",
        "action": action,
        "current_hold": is_held(latest),
        "exposure": doc.exposure_at_request,
        "review_date": review,
        "enforcement_mode": "Monitoring",
    }


def decide_hold_request(
    request,
    decision,
    reason,
):

    settings = check_credit_access()

    require("approve_credit")

    if decision not in (
        "Approved", "Rejected"
    ):

        frappe.throw(
            "Invalid hold decision."
        )

    reason = validate_reason(reason)

    identity = frappe.db.get_value(
        REQUEST,
        request,
        ["company", "customer"],
        as_dict=True,
    )

    if not identity:

        frappe.throw(
            "Credit hold request not found."
        )

    if identity.company != settings.company:

        frappe.throw(
            "Company access denied.",
            frappe.PermissionError,
        )

    frappe.get_doc(
        "Customer", identity.customer
    ).check_permission("read")

    lock_customer(identity.customer)

    rows = frappe.db.sql(
        """
        SELECT *
        FROM `tabCredit Hold Request`
        WHERE name = %s
        FOR UPDATE
        """,
        (request,),
        as_dict=True,
    )

    if not rows:

        frappe.throw("Request not found.")

    row = rows[0]

    if (
        row.company != settings.company
        or row.customer != identity.customer
    ):

        frappe.throw(
            "Request identity changed."
        )

    if row.request_status != "Pending":

        frappe.throw(
            "Only pending requests can be decided."
        )

    if row.requested_by == frappe.session.user:

        frappe.throw(
            "Maker-checker restriction: "
            "you cannot decide your own request."
        )

    latest = get_latest_decision(
        row.customer,
        settings.company,
        locked=True,
    )

    if decision == "Approved":

        if row.requested_action == "Hold":

            validate_customer(
                row.customer,
                settings,
            )

        validate_action(
            row.requested_action,
            row.reason_category,
            row.review_date,
        )

        latest_name = (
            latest.name if latest else ""
        )

        if latest_name != (
            row.previous_decision or ""
        ):

            frappe.throw(
                "Credit hold state changed. "
                "Create a new request."
            )

        validate_transition(
            row.requested_action,
            latest,
        )

    exposure = calculate_customer_exposure(
        row.customer,
        settings,
    )

    frappe.db.set_value(
        REQUEST,
        request,
        {
            "request_status": decision,
            "decided_by": frappe.session.user,
            "decided_on": now_datetime(),
            "decision_reason": reason,
            "exposure_at_decision":
                exposure["total_credit_exposure"],
        },
    )

    state = (
        row.requested_action == "Hold"
        if decision == "Approved"
        else is_held(latest)
    )

    return {
        "request": request,
        "status": decision,
        "action": row.requested_action,
        "credit_hold": state,
        "exposure_at_decision":
            exposure["total_credit_exposure"],
        "enforcement_mode": "Monitoring",
    }
