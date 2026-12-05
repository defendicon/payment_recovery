from payment_recovery.configuration.scope import company_endpoint
import frappe

from frappe.utils import flt

from payment_recovery.security.policies import (
    can,
    require,
)

from payment_recovery.credit.exposure import (
    check_credit_access,
    get_candidate_customers,
)

from payment_recovery.credit.profile import (
    classify_customer,
)

from payment_recovery.credit.policy import (
    get_unified_credit_profile,
)

from payment_recovery.credit.approval import (
    create_credit_request,
    decide_credit_request,
)

from payment_recovery.credit.temporary import (
    create_temporary_request,
    decide_temporary_request,
)

from payment_recovery.credit.hold import (
    create_hold_request,
    decide_hold_request,
)


REQUEST_TYPES = {
    "Permanent": "Credit Limit Request",
    "Temporary": "Temporary Credit Request",
    "Hold": "Credit Hold Request",
}


def get_capabilities():

    return {
        "can_view": can("view_company_customers"),
        "can_request": can("assign_customers"),
        "can_approve": can("approve_credit"),
        "can_manage_settings": can("manage_settings"),
    }


def get_request_doctype(request_type):

    if (
        not isinstance(request_type, str)
        or request_type not in REQUEST_TYPES
    ):

        frappe.throw("Invalid credit request type.")

    return REQUEST_TYPES[request_type]


def check_customer(customer):

    if not isinstance(customer, str) or not customer:

        frappe.throw("Customer is required.")

    doc = frappe.get_doc("Customer", customer)

    doc.check_permission("read")

    return doc


def get_visible_requests(doctype, company, status=None):

    if not frappe.has_permission(doctype, "read"):

        frappe.throw(
            "Credit request access denied.",
            frappe.PermissionError,
        )

    filters = {"company": company}

    if status:

        if status not in (
            "Pending", "Approved", "Rejected"
        ):

            frappe.throw("Invalid request status.")

        filters["request_status"] = status

    fields = [
        "name",
        "customer",
        "customer_name",
        "company",
        "currency",
        "request_status",
        "requested_by",
        "requested_on",
        "request_reason",
        "decided_by",
        "decided_on",
        "decision_reason",
        "exposure_at_decision",
    ]

    if doctype == "Credit Limit Request":

        fields.extend([
            "requested_limit",
            "requested_credit_days",
            "total_exposure",
            "previous_approved_limit",
            "native_credit_limit",
        ])

    elif doctype == "Temporary Credit Request":

        fields.extend([
            "permanent_limit",
            "additional_limit",
            "effective_limit",
            "valid_from",
            "valid_until",
            "exposure_at_request",
        ])

    elif doctype == "Credit Hold Request":

        fields.extend([
            "requested_action",
            "reason_category",
            "review_date",
            "exposure_at_request",
        ])

    return frappe.get_list(
        doctype,
        filters=filters,
        fields=fields,
        order_by="requested_on desc",
        limit_page_length=0,
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_dashboard(company=None):

    settings = check_credit_access()

    company = settings.company

    candidates = set(
        get_candidate_customers(company)
    )

    requests = {}

    # Include customers with existing credit policies
    # even when their financial exposure becomes zero.

    for kind, doctype in REQUEST_TYPES.items():

        records = get_visible_requests(
            doctype, company
        )

        requests[kind] = records

        candidates.update(
            row.customer
            for row in records
        )

    rows = []

    excluded_count = 0

    for customer in sorted(candidates):

        if not frappe.db.exists(
            "Customer", customer
        ):
            continue

        if not frappe.has_permission(
            "Customer",
            "read",
            doc=customer,
        ):
            continue

        classification = classify_customer(
            customer, settings
        )

        if classification["classification"] == "Excluded":

            excluded_count += 1

            continue

        profile = get_unified_credit_profile(
            customer
        )

        metrics = profile[
            "approved_policy_metrics"
        ]

        rows.append({
            "customer": customer,
            "customer_name":
                profile["customer_name"],
            "assigned_user":
                profile["assigned_user"],
            "financial_outstanding":
                profile["financial_outstanding"],
            "sales_order_exposure":
                profile["sales_order_exposure"],
            "delivery_exposure":
                profile["delivery_exposure"],
            "total_credit_exposure":
                profile["total_credit_exposure"],
            "native_erpnext_limit":
                profile["native_erpnext_limit"],
            "permanent_approved_limit":
                profile["permanent_approved_limit"],
            "temporary_additional_limit":
                profile["temporary_additional_limit"],
            "temporary_expiry":
                profile["temporary_expiry"],
            "effective_approved_limit":
                profile["effective_approved_limit"],
            "approved_credit_days":
                profile["approved_credit_days"],
            "credit_utilization":
                metrics["credit_utilization"],
            "excess_credit":
                metrics["excess_credit"],
            "available_credit":
                profile["policy_available_credit"],
            "policy_status":
                profile["policy_status"],
            "credit_hold":
                profile["credit_hold"],
            "hold_review_due":
                profile["hold_details"]["review_due"],
            "customer_disabled":
                profile["customer_disabled"],
            "payment_terms":
                profile["payment_terms"],
            "warnings":
                profile["policy_warnings"],
        })

    rows.sort(
        key=lambda row:
            row["total_credit_exposure"],
        reverse=True,
    )

    eligible = [
        row for row in rows
        if not row["customer_disabled"]
    ]

    configured = [
        row for row in eligible
        if row["effective_approved_limit"] is not None
    ]

    def total(field, source=None):

        if source is None:

            source = rows

        return flt(
            sum(
                flt(row.get(field))
                for row in source
            ),
            2,
        )

    pending = []

    for kind, records in requests.items():

        for record in records:

            if record.request_status == "Pending":

                pending.append({
                    **dict(record),
                    "request_type": kind,
                    "can_decide": bool(
                        can("approve_credit")
                        and record.requested_by
                            != frappe.session.user
                    ),
                })

    pending.sort(
        key=lambda row: str(
            row["requested_on"]
        ),
        reverse=True,
    )

    summary = {
        "customers": len(rows),
        "eligible_customers": len(eligible),
        "excluded_customers": excluded_count,
        "disabled_customers": sum(
            row["customer_disabled"]
            for row in rows
        ),
        "financial_outstanding":
            total("financial_outstanding"),
        "sales_order_exposure":
            total("sales_order_exposure"),
        "delivery_exposure":
            total("delivery_exposure"),
        "net_credit_exposure":
            total("total_credit_exposure"),
        "positive_credit_exposure": flt(
            sum(
                max(
                    row["total_credit_exposure"],
                    0
                )
                for row in rows
            ),
            2,
        ),
        "configured_policies":
            len(configured),
        "unconfigured_policies":
            len(eligible) - len(configured),
        "permanent_approved_limits":
            total(
                "permanent_approved_limit",
                configured,
            ),
        "active_temporary_limits":
            total(
                "temporary_additional_limit",
                configured,
            ),
        "effective_approved_limits":
            total(
                "effective_approved_limit",
                configured,
            ),
        "available_credit": (
            total("available_credit", configured)
            if configured else None
        ),
        "excess_credit": (
            total("excess_credit", configured)
            if configured else None
        ),
        "over_limit": sum(
            flt(row["excess_credit"]) > 0
            for row in configured
        ),
        "near_limit": sum(
            row["policy_status"] == "Near Limit"
            for row in configured
        ),
        "on_hold": sum(
            row["credit_hold"]
            for row in rows
        ),
        "hold_reviews_due": sum(
            row["hold_review_due"]
            for row in rows
        ),
        "pending_approvals": len(pending),
    }

    return {
        "company": company,
        "currency": frappe.db.get_value(
            "Company",
            company,
            "default_currency",
        ),
        "mode": "Monitoring",
        # Legacy flag describes this monitoring operation, not company sales policy.
        "sales_blocking_enabled": False,
        "enforcement_scope": "Monitoring operation only",
        "capabilities": get_capabilities(),
        "summary": summary,
        "customers": rows,
        "pending_approvals": pending,
    }


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_customer_profile(customer, company=None):

    check_credit_access()

    check_customer(customer)

    return get_unified_credit_profile(
        customer
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_credit_requests(
    request_type,
    status=None,
    company=None,
):

    settings = check_credit_access()

    doctype = get_request_doctype(
        request_type
    )

    return {
        "request_type": request_type,
        "records": get_visible_requests(
            doctype,
            settings.company,
            status,
        ),
        "capabilities": get_capabilities(),
    }


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def submit_permanent_request(
    customer,
    requested_limit,
    requested_credit_days,
    reason,
    company=None,
):

    check_credit_access()

    require("assign_customers")

    check_customer(customer)

    return create_credit_request(
        customer,
        requested_limit,
        requested_credit_days,
        reason,
    )


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def submit_temporary_request(
    customer,
    additional_limit,
    valid_from,
    valid_until,
    reason,
    company=None,
):

    check_credit_access()

    require("assign_customers")

    check_customer(customer)

    return create_temporary_request(
        customer,
        additional_limit,
        valid_from,
        valid_until,
        reason,
    )


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def submit_hold_request(
    customer,
    action,
    category,
    reason,
    review_date=None,
    company=None,
):

    check_credit_access()

    require("assign_customers")

    check_customer(customer)

    return create_hold_request(
        customer,
        action,
        category,
        reason,
        review_date,
    )


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def decide_request(
    request_type,
    request,
    decision,
    reason,
    company=None,
):

    settings = check_credit_access()

    require("approve_credit")

    doctype = get_request_doctype(
        request_type
    )

    doc = frappe.get_doc(
        doctype, request
    )

    doc.check_permission("read")

    if doc.company != settings.company:

        frappe.throw(
            "Credit request access denied.",
            frappe.PermissionError,
        )

    handlers = {
        "Permanent": decide_credit_request,
        "Temporary": decide_temporary_request,
        "Hold": decide_hold_request,
    }

    return handlers[request_type](
        request,
        decision,
        reason,
    )
