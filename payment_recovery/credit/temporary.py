import frappe

from frappe.utils import (
    flt,
    today,
    getdate,
    date_diff,
    now_datetime,
)

from payment_recovery.security.policies import require

from payment_recovery.credit.exposure import (
    check_credit_access,
    calculate_customer_exposure,
    calculate_metrics,
)

from payment_recovery.credit.approval import (
    validate_limit,
    validate_reason,
    validate_customer,
    lock_customer,
    get_latest_approval,
)

REQUEST = "Temporary Credit Request"

MAX_VALIDITY_DAYS = 90


def validate_period(valid_from, valid_until):

    if not valid_from or not valid_until:

        frappe.throw(
            "Both validity dates are required."
        )

    try:

        start = getdate(valid_from)
        end = getdate(valid_until)

    except Exception:

        frappe.throw("Invalid validity dates.")

    if start < getdate(today()):

        frappe.throw(
            "Temporary credit cannot start in the past."
        )

    if end < start:

        frappe.throw(
            "Expiry date cannot precede start date."
        )

    if date_diff(end, start) + 1 > MAX_VALIDITY_DAYS:

        frappe.throw(
            "Temporary credit validity cannot exceed 90 days."
        )

    return start, end


def facility_status(row, as_of=None):

    if row.request_status != "Approved":

        return row.request_status

    current = getdate(as_of or today())

    if current < getdate(row.valid_from):

        return "Scheduled"

    if current > getdate(row.valid_until):

        return "Expired"

    return "Active"


def get_overlapping_approvals(
    customer,
    company,
    valid_from,
    valid_until,
    exclude=None,
):

    return frappe.db.sql(
        """
        SELECT name
        FROM `tabTemporary Credit Request`
        WHERE customer = %s
            AND company = %s
            AND request_status = 'Approved'
            AND valid_from <= %s
            AND valid_until >= %s
            AND name != %s
        FOR UPDATE
        """,
        (
            customer,
            company,
            valid_until,
            valid_from,
            exclude or "",
        ),
        as_dict=True,
    )


def create_temporary_request(
    customer,
    additional_limit,
    valid_from,
    valid_until,
    reason,
):

    settings = check_credit_access()

    require("assign_customers")

    amount = validate_limit(additional_limit)

    reason = validate_reason(reason)

    start, end = validate_period(
        valid_from, valid_until
    )

    validate_customer(customer, settings)

    lock_customer(customer)

    validate_customer(customer, settings)

    permanent = get_latest_approval(
        customer,
        settings.company,
        locked=True,
    )

    if not permanent:

        frappe.throw(
            "A permanent approved credit policy is required."
        )

    base_limit = validate_limit(
        permanent.requested_limit
    )

    pending = frappe.db.sql(
        """
        SELECT name
        FROM `tabTemporary Credit Request`
        WHERE company = %s
            AND customer = %s
            AND request_status = 'Pending'
        FOR UPDATE
        """,
        (settings.company, customer),
    )

    if pending:

        frappe.throw(
            "A pending temporary credit request already exists."
        )

    if get_overlapping_approvals(
        customer,
        settings.company,
        start,
        end,
    ):

        frappe.throw(
            "An overlapping temporary credit approval exists."
        )

    exposure = calculate_customer_exposure(
        customer, settings
    )

    effective = validate_limit(
        base_limit + amount
    )

    doc = frappe.get_doc({
        "doctype": REQUEST,
        "company": settings.company,
        "customer": customer,
        "customer_name": exposure["customer_name"],
        "currency": exposure["currency"],
        "request_status": "Pending",
        "permanent_approval": permanent.name,
        "permanent_limit": base_limit,
        "native_credit_limit":
            exposure["effective_credit_limit"],
        "additional_limit": amount,
        "effective_limit": effective,
        "valid_from": start,
        "valid_until": end,
        "exposure_at_request":
            exposure["total_credit_exposure"],
        "request_reason": reason,
        "requested_by": frappe.session.user,
        "requested_on": now_datetime(),
        "enforcement_mode": "Monitoring",
    })

    doc.insert(ignore_permissions=True)

    return {
        "request": doc.name,
        "status": "Pending",
        "permanent_limit": base_limit,
        "additional_limit": amount,
        "effective_limit": effective,
        "valid_from": start,
        "valid_until": end,
        "proposed_metrics": calculate_metrics(
            doc.exposure_at_request,
            effective,
        ),
        "enforcement_mode": "Monitoring",
    }


def decide_temporary_request(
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

        frappe.throw("Temporary request not found.")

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
        FROM `tabTemporary Credit Request`
        WHERE name = %s
        FOR UPDATE
        """,
        (request,),
        as_dict=True,
    )

    if not rows:

        frappe.throw("Temporary request not found.")

    row = rows[0]

    if (
        row.company != settings.company
        or row.customer != identity.customer
    ):

        frappe.throw("Request identity changed.")

    if row.request_status != "Pending":

        frappe.throw(
            "Only pending requests can be decided."
        )

    if row.requested_by == frappe.session.user:

        frappe.throw(
            "Maker-checker restriction: "
            "you cannot decide your own request."
        )

    if decision == "Approved":

        validate_customer(
            row.customer, settings
        )

        start, end = validate_period(
            row.valid_from,
            row.valid_until,
        )

        permanent = get_latest_approval(
            row.customer,
            settings.company,
            locked=True,
        )

        if (
            not permanent
            or permanent.name != row.permanent_approval
        ):

            frappe.throw(
                "Permanent credit policy changed. "
                "Create a fresh temporary request."
            )

        if get_overlapping_approvals(
            row.customer,
            settings.company,
            start,
            end,
            exclude=request,
        ):

            frappe.throw(
                "An overlapping temporary credit approval exists."
            )

        amount = validate_limit(
            row.additional_limit
        )

        validate_limit(
            permanent.requested_limit + amount
        )

    exposure = calculate_customer_exposure(
        row.customer,
        settings,
    )

    if (
        decision == "Approved"
        and flt(
            exposure["effective_credit_limit"], 2
        ) != flt(row.native_credit_limit, 2)
    ):

        frappe.throw(
            "Native credit limit changed. "
            "Create a fresh temporary request."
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

    return {
        "request": request,
        "status": decision,
        "additional_limit": row.additional_limit,
        "exposure_at_decision":
            exposure["total_credit_exposure"],
        "enforcement_mode": "Monitoring",
    }


def resolve_active_facility(rows, permanent, as_of):

    active = [
        row for row in rows
        if facility_status(row, as_of) == "Active"
    ]

    if len(active) > 1:

        frappe.throw(
            "Multiple active temporary facilities. "
            "Management review required."
        )

    if not active or not permanent:

        return None

    row = active[0]

    # Do not carry an old temporary facility
    # into a newly approved permanent policy.

    if row.permanent_approval != permanent.name:

        return None

    return row


def get_effective_policy(customer):

    settings = check_credit_access()

    doc = frappe.get_doc("Customer", customer)

    doc.check_permission("read")

    validate_customer(customer, settings)

    permanent = get_latest_approval(
        customer,
        settings.company,
    )

    rows = frappe.get_all(
        REQUEST,
        filters={
            "company": settings.company,
            "customer": customer,
            "request_status": "Approved",
        },
        fields=[
            "name",
            "request_status",
            "permanent_approval",
            "additional_limit",
            "valid_from",
            "valid_until",
        ],
        limit_page_length=0,
    )

    active = resolve_active_facility(
        rows, permanent, today()
    )

    base = (
        flt(permanent.requested_limit, 2)
        if permanent else None
    )

    additional = (
        validate_limit(active.additional_limit)
        if active else 0
    )

    effective = (
        validate_limit(base + additional)
        if base is not None else None
    )

    exposure = calculate_customer_exposure(
        customer, settings
    )

    return {
        "customer": customer,
        "company": settings.company,
        "currency": exposure["currency"],
        "permanent_approved_limit": base,
        "permanent_approval": (
            permanent.name if permanent else None
        ),
        "temporary_additional_limit": additional,
        "temporary_approval": (
            active.name if active else None
        ),
        "temporary_expiry": (
            active.valid_until if active else None
        ),
        "effective_approved_limit": effective,
        "native_erpnext_limit":
            exposure["effective_credit_limit"],
        "total_credit_exposure":
            exposure["total_credit_exposure"],
        "approved_policy_metrics": calculate_metrics(
            exposure["total_credit_exposure"],
            effective or 0,
        ),
        "enforcement_mode": "Monitoring",
    }
