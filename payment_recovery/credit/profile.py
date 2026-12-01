import frappe

from frappe.utils import flt, today, date_diff

from payment_recovery.recovery import (
    get_exclusion_reason,
)

from payment_recovery.credit.exposure import (
    check_credit_access,
    calculate_customer_exposure,
    get_credit_overview,
)


def classify_customer(customer, settings):

    doc = frappe.get_doc(
        "Customer", customer
    )

    doc.check_permission("read")

    context = frappe._dict({
        "customer": doc.name,
        "is_internal_customer":
            doc.get("is_internal_customer") or 0,
    })

    reason = get_exclusion_reason(
        context, settings
    )

    return {
        "classification": (
            "Excluded"
            if reason
            else "Commercial"
        ),
        "exclusion_reason": reason,
        "disabled": bool(doc.disabled),
    }


def summarize_exposure(rows):

    def total(field):

        return flt(
            sum(
                flt(row.get(field))
                for row in rows
            ),
            2
        )

    configured = [
        row for row in rows
        if row["effective_credit_limit"] > 0
    ]

    return {
        "customers": len(rows),
        "configured_limits": len(configured),
        "unconfigured_limits":
            len(rows) - len(configured),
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
                    flt(row["total_credit_exposure"]),
                    0
                )
                for row in rows
            ),
            2
        ),
        "customer_credit_balances": flt(
            sum(
                max(
                    -flt(row["financial_outstanding"]),
                    0
                )
                for row in rows
            ),
            2
        ),
        "total_effective_limits":
            total("effective_credit_limit"),
        "available_credit": (
            total("available_credit")
            if configured else None
        ),
        "excess_credit": (
            total("excess_credit")
            if configured else None
        ),
        "over_limit": sum(
            row["credit_status"] == "Over Limit"
            for row in rows
        ),
        "near_limit": sum(
            row["credit_status"] == "Near Limit"
            for row in rows
        ),
    }


def get_commercial_overview():

    settings = check_credit_access()

    overview = get_credit_overview()

    commercial = []
    excluded = []

    for row in overview["customers"]:

        row = {
            **row,
            **classify_customer(
                row["customer"],
                settings,
            ),
        }

        if row["classification"] == "Excluded":

            excluded.append(row)

        else:

            commercial.append(row)

    return {
        "mode": "MONITORING",
        "company": overview["company"],
        "currency": overview["currency"],
        "summary":
            summarize_exposure(commercial),
        "excluded_summary":
            summarize_exposure(excluded),
        "all_customer_summary":
            summarize_exposure(
                commercial + excluded
            ),
        "customers": commercial,
        "excluded_customers": excluded,
    }


def get_order_exposure(customer, company):

    # This method uses standard Sales Order
    # permissions and customer/company filters.

    if not frappe.has_permission(
        "Sales Order", "read"
    ):

        return {
            "accessible": False,
            "orders": [],
        }

    orders = frappe.get_list(
        "Sales Order",
        filters={
            "company": company,
            "customer": customer,
            "docstatus": 1,
            "per_billed": ["<", 100],
            "status": ["!=", "Closed"],
        },
        fields=[
            "name",
            "transaction_date",
            "delivery_date",
            "status",
            "currency",
            "base_grand_total",
            "per_billed",
            "per_delivered",
            "advance_paid",
        ],
        order_by="transaction_date asc",
        limit_page_length=0,
    )

    rows = []

    for order in orders:

        age = date_diff(
            today(),
            order.transaction_date
        )

        delivery_overdue = (
            max(
                date_diff(
                    today(),
                    order.delivery_date
                ),
                0
            )
            if order.delivery_date
            and flt(order.per_delivered) < 100
            else 0
        )

        unbilled = flt(
            flt(order.base_grand_total)
            * (100 - flt(order.per_billed))
            / 100,
            2
        )

        rows.append({
            **dict(order),
            "order_age_days": age,
            "delivery_overdue_days":
                delivery_overdue,
            "unbilled_exposure": unbilled,
            "review_required": bool(
                delivery_overdue > 0
            ),
        })

    return {
        "accessible": True,
        "orders": rows,
        "visible_orders": len(rows),
        "visible_unbilled_exposure": flt(
            sum(
                row["unbilled_exposure"]
                for row in rows
            ),
            2
        ),
        "overdue_delivery_orders": sum(
            row["delivery_overdue_days"] > 0
            for row in rows
        ),
    }


def get_credit_profile(customer):

    settings = check_credit_access()

    profile = calculate_customer_exposure(
        customer, settings
    )

    profile.update(
        classify_customer(
            customer, settings
        )
    )

    orders = get_order_exposure(
        customer,
        settings.company,
    )

    profile["order_details"] = orders

    warnings = list(
        profile.get("warnings") or []
    )

    if profile["classification"] == "Excluded":

        warnings.append(
            profile["exclusion_reason"]
        )

    if profile["customer_disabled"]:

        warnings.append(
            "Customer is disabled."
        )

    if profile["effective_credit_limit"] <= 0:

        warnings.append(
            "No positive native credit limit configured."
        )

    if not profile.get("payment_terms"):

        warnings.append(
            "No payment terms configured."
        )

    if orders.get("overdue_delivery_orders"):

        warnings.append(
            "Open orders have overdue deliveries. "
            "Review pending fulfillment."
        )

    profile["profile_warnings"] = warnings

    profile["enforcement_mode"] = "Monitoring"

    profile["credit_hold"] = None

    profile["temporary_credit_limit"] = None

    return profile
