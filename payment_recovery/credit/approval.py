import math

import frappe

from frappe.utils import flt, now_datetime

from erpnext.selling.doctype.customer.customer import (
    get_credit_limit,
)

from payment_recovery.security.policies import (
    can,
    require,
)

from payment_recovery.credit.exposure import (
    check_credit_access,
    calculate_customer_exposure,
    calculate_metrics,
)

from payment_recovery.credit.profile import (
    classify_customer,
)

REQUEST = "Credit Limit Request"


def validate_reason(reason):

    if not isinstance(reason, str):

        frappe.throw("Business justification is required.")

    reason = reason.strip()

    if not reason or len(reason) > 2000:

        frappe.throw(
            "Enter a justification of up to 2000 characters."
        )

    return reason


def validate_limit(value):

    try:
        amount = float(value)
    except (TypeError, ValueError):
        frappe.throw("Invalid credit limit.")

    if (
        not math.isfinite(amount)
        or amount <= 0
        or amount > 100000000000
    ):

        frappe.throw(
            "Enter a valid positive credit limit."
        )

    amount = flt(amount, 2)

    if amount <= 0:

        frappe.throw("Credit limit must be positive.")

    return amount


def validate_days(value):

    try:
        days = float(value)
    except (TypeError, ValueError):
        frappe.throw("Invalid credit days.")

    if (
        not math.isfinite(days)
        or not days.is_integer()
        or days < 0
        or days > 365
    ):

        frappe.throw(
            "Credit days must be a whole number from 0 to 365."
        )

    return int(days)


def lock_customer(customer):

    rows = frappe.db.sql(
        """
        SELECT name
        FROM `tabCustomer`
        WHERE name = %s
        FOR UPDATE
        """,
        (customer,),
    )

    if not rows:

        frappe.throw("Customer not found.")


def validate_customer(customer, settings):

    classification = classify_customer(
        customer, settings
    )

    if classification["classification"] != "Commercial":

        frappe.throw(
            "Excluded customers cannot receive "
            "commercial credit approvals."
        )

    if classification["disabled"]:

        frappe.throw(
            "Disabled customers cannot receive "
            "credit approvals."
        )


def get_latest_approval(customer, company, locked=False):

    query = """
        SELECT
            name,
            requested_limit,
            requested_credit_days,
            decided_on,
            decided_by
        FROM `tabCredit Limit Request`
        WHERE customer = %s
            AND company = %s
            AND request_status = 'Approved'
        ORDER BY decided_on DESC, name DESC
        LIMIT 1
    """

    if locked:
        query += " FOR UPDATE"

    rows = frappe.db.sql(
        query,
        (customer, company),
        as_dict=True,
    )

    return rows[0] if rows else None


def get_approved_policy(customer):

    settings = check_credit_access()

    doc = frappe.get_doc("Customer", customer)

    doc.check_permission("read")

    row = get_latest_approval(
        customer,
        settings.company,
    )

    return {
        "approved_limit": (
            flt(row.requested_limit, 2)
            if row else None
        ),
        "approved_credit_days": (
            row.requested_credit_days
            if row else None
        ),
        "approval_reference": (
            row.name if row else None
        ),
        "approved_on": (
            row.decided_on if row else None
        ),
        "approved_by": (
            row.decided_by if row else None
        ),
        "enforcement_mode": "Monitoring",
    }


def create_credit_request(
    customer,
    requested_limit,
    requested_credit_days,
    reason,
):

    settings = check_credit_access()

    require("assign_customers")

    amount = validate_limit(
        requested_limit
    )

    days = validate_days(
        requested_credit_days
    )

    reason = validate_reason(reason)

    validate_customer(customer, settings)

    lock_customer(customer)

    validate_customer(customer, settings)

    pending = frappe.db.sql(
        """
        SELECT name
        FROM `tabCredit Limit Request`
        WHERE company = %s
            AND customer = %s
            AND request_status = 'Pending'
        FOR UPDATE
        """,
        (settings.company, customer),
    )

    if pending:

        frappe.throw(
            "A pending credit request already exists "
            "for this customer."
        )

    previous = get_latest_approval(
        customer,
        settings.company,
        locked=True,
    )

    exposure = calculate_customer_exposure(
        customer, settings
    )

    doc = frappe.get_doc({
        "doctype": REQUEST,
        "company": settings.company,
        "customer": customer,
        "customer_name": exposure["customer_name"],
        "currency": exposure["currency"],
        "request_status": "Pending",
        "financial_outstanding":
            exposure["financial_outstanding"],
        "sales_order_exposure":
            exposure["sales_order_exposure"],
        "delivery_exposure":
            exposure["delivery_exposure"],
        "total_exposure":
            exposure["total_credit_exposure"],
        "native_credit_limit":
            exposure["effective_credit_limit"],
        "previous_approved_limit": (
            previous.requested_limit
            if previous else 0
        ),
        "previous_approval": (
            previous.name if previous else None
        ),
        "requested_limit": amount,
        "requested_credit_days": days,
        "request_reason": reason,
        "requested_by": frappe.session.user,
        "requested_on": now_datetime(),
        "enforcement_mode": "Monitoring",
    })

    doc.insert(ignore_permissions=True)

    return {
        "request": doc.name,
        "status": doc.request_status,
        "requested_limit": amount,
        "requested_credit_days": days,
        "exposure_at_request": doc.total_exposure,
        "proposed_metrics": calculate_metrics(
            doc.total_exposure, amount
        ),
        "enforcement_mode": "Monitoring",
    }


def decide_credit_request(
    request,
    decision,
    reason,
):

    settings = check_credit_access()

    require("approve_credit")

    if decision not in (
        "Approved", "Rejected"
    ):

        frappe.throw("Invalid credit decision.")

    reason = validate_reason(reason)

    identity = frappe.db.get_value(
        REQUEST,
        request,
        ["company", "customer"],
        as_dict=True,
    )

    if not identity:

        frappe.throw("Credit request not found.")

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
        FROM `tabCredit Limit Request`
        WHERE name = %s
        FOR UPDATE
        """,
        (request,),
        as_dict=True,
    )

    if not rows:

        frappe.throw("Credit request not found.")

    row = rows[0]

    if (
        row.company != settings.company
        or row.customer != identity.customer
    ):

        frappe.throw("Request identity changed.")

    if row.request_status != "Pending":

        frappe.throw(
            "Only pending credit requests can be decided."
        )

    if row.requested_by == frappe.session.user:

        frappe.throw(
            "Maker-checker restriction: "
            "you cannot decide your own credit request."
        )

    if decision == "Approved":

        validate_customer(
            row.customer, settings
        )

        validate_limit(row.requested_limit)

        validate_days(
            row.requested_credit_days
        )

        latest = get_latest_approval(
            row.customer,
            settings.company,
            locked=True,
        )

        latest_name = latest.name if latest else ""

        if latest_name != (row.previous_approval or ""):

            frappe.throw(
                "Approved policy changed after request. "
                "Reject this request and create a new one."
            )

        current_native = flt(
            get_credit_limit(
                row.customer,
                settings.company,
            ),
            2,
        )

        if current_native != flt(
            row.native_credit_limit, 2
        ):

            frappe.throw(
                "Native credit limit changed after request. "
                "Reject this request and create a new one."
            )

    exposure = calculate_customer_exposure(
        row.customer, settings
    )

    # Update only the approved request record.
    # Native Customer Credit Limit is not modified.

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

    return {
        "request": request,
        "status": decision,
        "requested_limit":
            row.requested_limit,
        "exposure_at_decision":
            exposure["total_credit_exposure"],
        "native_credit_limit":
            exposure["effective_credit_limit"],
        "enforcement_mode": "Monitoring",
    }
