import frappe

from frappe.utils import flt, now_datetime

from erpnext.selling.doctype.customer.customer import (
    get_credit_limit,
    get_customer_outstanding,
)

from payment_recovery.recovery import get_settings

from payment_recovery.security.policies import (
    can,
    require,
    can_access_company,
)

ACCOUNT = "Customer Recovery Account"


def check_credit_access():

    require("view_dashboard")
    require("view_company_customers")

    settings = get_settings()

    if not can_access_company(settings.company):

        frappe.throw(
            "Credit company access denied.",
            frappe.PermissionError,
        )

    return settings


def get_limit_details(customer, company):

    customer_limit = frappe.db.get_value(
        "Customer Credit Limit",
        {
            "parent": customer,
            "parenttype": "Customer",
            "company": company,
        },
        [
            "credit_limit",
            "bypass_credit_limit_check",
            "overdue_billing_threshold",
        ],
        as_dict=True,
    )

    group = frappe.db.get_value(
        "Customer",
        customer,
        "customer_group",
    )

    group_limit = None

    if group:

        group_limit = frappe.db.get_value(
            "Customer Credit Limit",
            {
                "parent": group,
                "parenttype": "Customer Group",
                "company": company,
            },
            [
                "credit_limit",
                "bypass_credit_limit_check",
            ],
            as_dict=True,
        )

    company_limit = flt(
        frappe.db.get_value(
            "Company",
            company,
            "credit_limit",
        )
    )

    effective_limit = flt(
        get_credit_limit(customer, company),
        2,
    )

    if customer_limit and flt(
        customer_limit.credit_limit
    ):

        source = "Customer"

    elif (
        group_limit
        and flt(group_limit.credit_limit)
        and not group_limit.bypass_credit_limit_check
    ):

        source = "Customer Group"

    elif company_limit:

        source = "Company"

    else:

        source = "Not Configured"

    return {
        "effective_credit_limit": effective_limit,
        "credit_limit_source": source,
        "customer_credit_limit": (
            flt(customer_limit.credit_limit, 2)
            if customer_limit else 0
        ),
        "group_credit_limit": (
            flt(group_limit.credit_limit, 2)
            if group_limit else 0
        ),
        "company_credit_limit": company_limit,
        "sales_order_bypass_configured": bool(
            customer_limit
            and customer_limit.bypass_credit_limit_check
        ),
        "overdue_billing_threshold": (
            flt(
                customer_limit.overdue_billing_threshold,
                2,
            )
            if customer_limit else 0
        ),
    }


def get_financial_outstanding(customer, company):

    result = frappe.db.sql(
        """
        SELECT
            COALESCE(SUM(debit - credit), 0)
        FROM `tabGL Entry`
        WHERE party_type = 'Customer'
            AND party = %s
            AND company = %s
            AND is_cancelled = 0
        """,
        (customer, company),
    )

    return flt(result[0][0], 2)


def calculate_metrics(exposure, credit_limit):

    exposure = flt(exposure, 2)
    credit_limit = flt(credit_limit, 2)

    if credit_limit <= 0:

        return {
            "credit_status": "Not Configured",
            "credit_utilization": None,
            "available_credit": None,
            "excess_credit": None,
        }

    utilization = flt(
        max(exposure, 0) / credit_limit * 100,
        2,
    )

    available = flt(
        max(credit_limit - exposure, 0),
        2,
    )

    excess = flt(
        max(exposure - credit_limit, 0),
        2,
    )

    if exposure > credit_limit:

        status = "Over Limit"

    elif exposure == credit_limit:

        status = "Limit Reached"

    elif utilization >= 80:

        status = "Near Limit"

    else:

        status = "Within Limit"

    return {
        "credit_status": status,
        "credit_utilization": utilization,
        "available_credit": available,
        "excess_credit": excess,
    }


def resolve_payment_terms(customer_doc, company):

    if customer_doc.get("payment_terms"):

        return {
            "payment_terms":
                customer_doc.payment_terms,
            "payment_terms_source": "Customer",
        }

    if customer_doc.customer_group:

        group_terms = frappe.db.get_value(
            "Customer Group",
            customer_doc.customer_group,
            "payment_terms",
        )

        if group_terms:

            return {
                "payment_terms": group_terms,
                "payment_terms_source":
                    "Customer Group",
            }

    company_terms = frappe.db.get_value(
        "Company",
        company,
        "payment_terms",
    )

    return {
        "payment_terms": company_terms,
        "payment_terms_source": (
            "Company"
            if company_terms
            else "Not Configured"
        ),
    }


def get_customer_exposure(customer):

    settings = check_credit_access()

    return calculate_customer_exposure(
        customer,
        settings,
    )


def calculate_customer_exposure(
    customer,
    settings,
):

    require("view_company_customers")

    company = settings.company

    if not can_access_company(company):

        frappe.throw(
            "Company access denied.",
            frappe.PermissionError,
        )

    customer_doc = frappe.get_doc(
        "Customer", customer
    )

    customer_doc.check_permission("read")

    financial_outstanding = (
        get_financial_outstanding(
            customer, company
        )
    )

    native_full_exposure = flt(
        get_customer_outstanding(
            customer,
            company,
            ignore_outstanding_sales_order=False,
        ),
        2,
    )

    native_without_orders = flt(
        get_customer_outstanding(
            customer,
            company,
            ignore_outstanding_sales_order=True,
        ),
        2,
    )

    sales_order_exposure = flt(
        native_full_exposure
        - native_without_orders,
        2,
    )

    delivery_exposure = flt(
        native_without_orders
        - financial_outstanding,
        2,
    )

    limits = get_limit_details(
        customer, company
    )

    metrics = calculate_metrics(
        native_full_exposure,
        limits["effective_credit_limit"],
    )

    # Only use recovery account data that the
    # current user can read.

    accounts = frappe.get_list(
        ACCOUNT,
        filters={
            "company": company,
            "customer": customer,
        },
        fields=[
            "name",
            "outstanding_balance",
            "assigned_user",
            "recovery_status",
        ],
        limit_page_length=2,
    )

    if len(accounts) > 1:

        frappe.throw(
            "Duplicate customer recovery account."
        )

    account = (
        accounts[0] if accounts else None
    )

    recovery_balance = (
        flt(account.outstanding_balance, 2)
        if account else None
    )

    currency = frappe.db.get_value(
        "Company",
        company,
        "default_currency",
    )

    warnings = []

    if customer_doc.get(
        "default_currency"
    ) not in (None, "", currency):

        warnings.append(
            "Foreign currency customer: "
            "native exposure requires currency review."
        )

    if sales_order_exposure < 0:

        warnings.append(
            "Negative Sales Order exposure."
        )

    if delivery_exposure < 0:

        warnings.append(
            "Negative Delivery Note exposure."
        )

    if limits["effective_credit_limit"] < 0:

        warnings.append(
            "Invalid negative credit limit."
        )

    if limits[
        "sales_order_bypass_configured"
    ]:

        warnings.append(
            "Sales Order credit check bypass is configured."
        )

    return {
        "company": company,
        "currency": currency,
        "customer": customer,
        "customer_name":
            customer_doc.customer_name,
        "customer_group":
            customer_doc.customer_group,
        "customer_disabled": bool(
            customer_doc.disabled
        ),
        "recovery_account": (
            account.name if account else None
        ),
        "assigned_user": (
            account.assigned_user
            if account else None
        ),
        "recovery_balance": recovery_balance,
        "financial_outstanding":
            financial_outstanding,
        "sales_order_exposure":
            sales_order_exposure,
        "delivery_exposure":
            delivery_exposure,
        "total_credit_exposure":
            native_full_exposure,
        "exposure_without_sales_orders":
            native_without_orders,
        "balance_difference": (
            flt(
                financial_outstanding
                - recovery_balance,
                2,
            )
            if recovery_balance is not None
            else None
        ),
        **limits,
        **metrics,
        **resolve_payment_terms(
            customer_doc, company
        ),
        "warnings": warnings,
        "calculated_on": str(now_datetime()),
    }


def get_candidate_customers(company):

    # Credit monitoring must also cover customers
    # with open sales commitments but no receivables.

    rows = frappe.db.sql(
        """
        SELECT DISTINCT customer
        FROM (
            SELECT party AS customer
            FROM `tabGL Entry`
            WHERE company = %s
                AND party_type = 'Customer'
                AND is_cancelled = 0
            GROUP BY party
            HAVING ABS(SUM(debit - credit)) > 0.005

            UNION

            SELECT customer
            FROM `tabSales Order`
            WHERE company = %s
                AND docstatus = 1
                AND per_billed < 100
                AND status != 'Closed'

            UNION

            SELECT customer
            FROM `tabDelivery Note`
            WHERE company = %s
                AND docstatus = 1
                AND per_billed < 100
                AND status NOT IN ('Closed', 'Stopped')

            UNION

            SELECT customer
            FROM `tabCustomer Recovery Account`
            WHERE company = %s
                AND recovery_status IN (
                    'Active', 'On Hold'
                )
        ) AS credit_customers
        WHERE customer IS NOT NULL
            AND customer != ''
        """,
        (company, company, company, company),
    )

    return sorted({
        row[0] for row in rows
    })


def get_credit_overview():

    settings = check_credit_access()

    customers = get_candidate_customers(
        settings.company
    )

    rows = []

    for customer in customers:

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

        row = calculate_customer_exposure(
            customer,
            settings,
        )

        rows.append(row)

    rows.sort(
        key=lambda row:
            row["total_credit_exposure"],
        reverse=True,
    )

    configured = [
        row for row in rows
        if row["effective_credit_limit"] > 0
    ]

    unconfigured = [
        row for row in rows
        if row["effective_credit_limit"] <= 0
    ]

    def total(field, source=None):

        source = (
            rows if source is None else source
        )

        return flt(
            sum(
                flt(row.get(field))
                for row in source
            ),
            2,
        )

    summary = {
        "customers": len(rows),
        "configured_limits": len(configured),
        "unconfigured_limits": len(unconfigured),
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
        "unconfigured_credit_exposure":
            total(
                "total_credit_exposure",
                unconfigured
            ),
        "total_effective_limits":
            total(
                "effective_credit_limit",
                configured
            ),
        "available_credit":
            total(
                "available_credit",
                configured
            ),
        "excess_credit":
            total(
                "excess_credit",
                configured
            ),
        "over_limit": sum(
            row["credit_status"] == "Over Limit"
            for row in rows
        ),
        "limit_reached": sum(
            row["credit_status"] == "Limit Reached"
            for row in rows
        ),
        "near_limit": sum(
            row["credit_status"] == "Near Limit"
            for row in rows
        ),
        "warning_customers": sum(
            bool(row["warnings"])
            for row in rows
        ),
    }

    return {
        "mode": "MONITORING",
        "company": settings.company,
        "currency": frappe.db.get_value(
            "Company",
            settings.company,
            "default_currency",
        ),
        "summary": summary,
        "customers": rows,
    }
