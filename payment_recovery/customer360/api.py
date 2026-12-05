from payment_recovery.configuration.scope import company_endpoint
import frappe

from frappe.utils import (
    flt,
    cint,
    today,
    now_datetime,
    date_diff,
)

from payment_recovery.credit.exposure import (
    check_credit_access,
)

from payment_recovery.credit.policy import (
    get_unified_credit_profile,
)

from payment_recovery.credit.profile import (
    classify_customer,
)

from payment_recovery.credit import risk_api

from payment_recovery.security.document_access import (
    allowed_accounts,
)


MAX_PAGE_SIZE = 100

CUSTOMER_FIELDS = [
    "name",
    "customer_name",
    "customer_group",
    "customer_type",
    "territory",
    "disabled",
]

ACCOUNT_FIELDS = [
    "name",
    "company",
    "customer",
    "assigned_user",
    "recovery_status",
    "outstanding_balance",
    "invoice_overdue",
    "priority",
    "last_payment_date",
    "last_payment_amount",
    "last_followup_date",
    "next_followup_date",
    "broken_promises",
    "last_sync",
]

SECTIONS = {
    "invoices": {
        "doctype": "Sales Invoice",
        "customer_field": "customer",
        "date_field": "posting_date",
        "filters": {"docstatus": 1},
        "fields": [
            "name",
            "posting_date",
            "due_date",
            "status",
            "currency",
            "party_account_currency",
            "grand_total",
            "base_grand_total",
            "outstanding_amount",
            "is_return",
            "return_against",
            "is_opening",
            "debit_to",
        ],
    },

    "payments": {
        "doctype": "Payment Entry",
        "customer_field": "party",
        "date_field": "posting_date",
        "filters": {
            "docstatus": 1,
            "party_type": "Customer",
        },
        "fields": [
            "name",
            "posting_date",
            "payment_type",
            "mode_of_payment",
            "base_paid_amount",
            "base_received_amount",
            "paid_from_account_currency",
            "paid_to_account_currency",
            "paid_amount",
            "received_amount",
            "total_allocated_amount",
            "unallocated_amount",
            "reference_no",
            "reference_date",
            "status",
            "is_opening",
        ],
    },

    "orders": {
        "doctype": "Sales Order",
        "customer_field": "customer",
        "date_field": "transaction_date",
        "filters": {"docstatus": 1},
        "fields": [
            "name",
            "transaction_date",
            "delivery_date",
            "status",
            "currency",
            "grand_total",
            "base_grand_total",
            "per_billed",
            "per_delivered",
            "advance_paid",
        ],
    },

    "deliveries": {
        "doctype": "Delivery Note",
        "customer_field": "customer",
        "date_field": "posting_date",
        "filters": {"docstatus": 1},
        "fields": [
            "name",
            "posting_date",
            "status",
            "currency",
            "grand_total",
            "base_grand_total",
            "per_billed",
            "is_return",
            "return_against",
        ],
    },

    "commitments": {
        "doctype": "Customer Payment Commitment",
        "customer_field": "customer",
        "date_field": "commitment_datetime",
        "filters": {},
        "recovery_scoped": True,
        "fields": [
            "name",
            "recovery_account",
            "commitment_datetime",
            "commitment_date",
            "promised_date",
            "promised_amount",
            "received_amount",
            "remaining_amount",
            "commitment_status",
            "assigned_user",
            "remarks",
            "last_checked",
        ],
    },

    "followups": {
        "doctype": "Payment Recovery Follow-up",
        "customer_field": "customer",
        "date_field": "followup_datetime",
        "filters": {},
        "recovery_scoped": True,
        "fields": [
            "name",
            "recovery_account",
            "followup_datetime",
            "followup_by",
            "contact_method",
            "outcome",
            "promised_amount",
            "promised_date",
            "next_followup_date",
            "remarks",
        ],
    },

    "allocations": {
        "doctype": "Recovery Payment Allocation",
        "customer_field": "customer",
        "date_field": "allocated_on",
        "filters": {},
        "recovery_scoped": True,
        "fields": [
            "name",
            "commitment",
            "payment_entry",
            "posting_date",
            "allocated_amount",
            "allocation_status",
            "allocated_on",
            "remarks",
        ],
    },
}


def deny():

    frappe.throw(
        "Customer 360: Access denied.",
        frappe.PermissionError,
    )


def check_access():

    settings = check_credit_access()

    if not frappe.has_permission(
        "Customer", "read"
    ):

        deny()

    return settings


def validate_customer(customer):

    if (
        not isinstance(customer, str)
        or not customer
        or len(customer) > 140
    ):

        frappe.throw("Invalid customer.")

    if not frappe.db.exists(
        "Customer", customer
    ):

        deny()

    if not frappe.has_permission(
        "Customer",
        "read",
        doc=customer,
    ):

        deny()


def validate_pagination(page, page_size):

    page = risk_api.validate_integer(
        page, 1, 100000, "page"
    )

    page_size = risk_api.validate_integer(
        page_size,
        1,
        MAX_PAGE_SIZE,
        "page size",
    )

    return page, page_size


def pagination(rows, page, page_size):

    total = len(rows)

    start = (page - 1) * page_size

    return {
        "records": rows[start:start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (
            total + page_size - 1
        ) // page_size,
        "has_next": start + page_size < total,
        "has_previous": page > 1,
    }


def empty_section(page, page_size):

    return {
        "accessible": False,
        "records": [],
        "total": None,
        "page": page,
        "page_size": page_size,
        "total_pages": None,
        "has_next": False,
        "has_previous": False,
    }


def scoped_account_names(settings, customer):

    if not frappe.has_permission(
        "Customer Recovery Account", "read"
    ):

        return []

    rows = frappe.get_list(
        "Customer Recovery Account",
        filters={
            "company": settings.company,
            "customer": customer,
        },
        fields=["name"],
        limit_page_length=0,
    )

    permitted = set(allowed_accounts())

    return [
        row.name
        for row in rows
        if row.name in permitted
    ]


def get_recovery_account(settings, customer):

    if not frappe.has_permission(
        "Customer Recovery Account", "read"
    ):

        return {
            "accessible": False,
            "record": None,
        }

    names = scoped_account_names(
        settings, customer
    )

    if not names:

        return {
            "accessible": True,
            "record": None,
        }

    if len(names) != 1:

        frappe.throw(
            "Duplicate recovery accounts detected."
        )

    rows = frappe.get_list(
        "Customer Recovery Account",
        filters={
            "name": names[0],
            "company": settings.company,
            "customer": customer,
        },
        fields=ACCOUNT_FIELDS,
        limit_page_length=1,
    )

    return {
        "accessible": True,
        "record": (
            dict(rows[0]) if rows else None
        ),
    }


def get_visible_section(
    settings,
    customer,
    section,
    extra_filters=None,
):

    config = SECTIONS[section]

    doctype = config["doctype"]

    if not frappe.has_permission(
        doctype, "read"
    ):

        return None

    filters = {
        "company": settings.company,
        config["customer_field"]: customer,
        **config["filters"],
    }

    if extra_filters:

        filters.update(extra_filters)

    if config.get("recovery_scoped"):

        accounts = scoped_account_names(
            settings, customer
        )

        if not accounts:

            return []

        if section == "allocations":

            if not frappe.has_permission(
                "Customer Payment Commitment",
                "read",
            ):

                return None

            commitments = frappe.get_list(
                "Customer Payment Commitment",
                filters={
                    "company": settings.company,
                    "customer": customer,
                    "recovery_account": [
                        "in", accounts
                    ],
                },
                pluck="name",
                limit_page_length=0,
            )

            if not commitments:

                return []

            filters["commitment"] = [
                "in", commitments
            ]

        else:

            filters["recovery_account"] = [
                "in", accounts
            ]

    rows = frappe.get_list(
        doctype,
        filters=filters,
        fields=config["fields"],
        order_by=(
            config["date_field"]
            + " desc, name desc"
        ),
        limit_page_length=0,
    )

    return [dict(row) for row in rows]


def section_response(
    customer,
    section,
    page=1,
    page_size=25,
    extra_filters=None,
):

    settings = check_access()

    validate_customer(customer)

    page, page_size = validate_pagination(
        page, page_size
    )

    rows = get_visible_section(
        settings,
        customer,
        section,
        extra_filters,
    )

    if rows is None:

        result = empty_section(
            page, page_size
        )

    else:

        result = pagination(
            rows,
            page,
            page_size,
        )

        result["accessible"] = True

    result.update({
        "company": settings.company,
        "customer": customer,
        "section": section,
        "scope": "Permission-filtered documents",
    })

    return result


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def search_customers(
    search="",
    page=1,
    page_size=25,
    include_disabled=0,
    company=None,
):

    settings = check_access()

    page, page_size = validate_pagination(
        page, page_size
    )

    include_disabled = (
        risk_api.validate_integer(
            include_disabled,
            0,
            1,
            "include disabled",
        )
    )

    if (
        not isinstance(search, str)
        or len(search) > 140
    ):

        frappe.throw("Invalid search.")

    filters = {}

    if not include_disabled:

        filters["disabled"] = 0


    from frappe.model import get_permitted_fields

    permitted = set(
        get_permitted_fields(
            "Customer",
            user=frappe.session.user,
            permission_type="read",
        )
    )

    contact_fields = [
        field for field in (
            "mobile_no",
            "email_id",
            "tax_id",
        )
        if field in permitted
        and frappe.get_meta("Customer").has_field(field)
    ]

    fields = list(dict.fromkeys(
        list(CUSTOMER_FIELDS) + contact_fields
    ))

    query = search.strip().casefold()

    searchable = [
        field for field in (
            "name",
            "customer_name",
            *contact_fields,
        )
        if field in permitted or field == "name"
    ]

    def normalized_digits(value):
        return "".join(
            char for char in str(value or "")
            if char.isdigit()
        )

    def mobile_keys(value):

        digits = normalized_digits(value)

        keys = {digits}

        if digits.startswith("00"):
            keys.add(digits[2:])

        if digits.startswith("0"):
            keys.add(digits[1:])

        if len(digits) >= 10:
            keys.add(digits[-10:])

        return {
            key for key in keys
            if len(key) >= 4
        }

    phone_query = (
        bool(query)
        and all(
            char.isdigit() or char in "+()- ."
            for char in query
        )
        and len(normalized_digits(query)) >= 4
    )

    or_filters = []

    if query:

        or_filters = [
            [field, "like", "%" + search.strip() + "%"]
            for field in searchable
        ]

        if phone_query and "mobile_no" in contact_fields:

            digits = normalized_digits(query)

            or_filters.append([
                "mobile_no",
                "like",
                "%" + "%".join(digits[-4:]) + "%",
            ])

    rows = frappe.get_list(
        "Customer",
        filters=filters,
        or_filters=or_filters or None,
        fields=fields,
        order_by="customer_name asc, name asc",
        limit_page_length=0,
    )

    result = []

    for row in rows:

        text_match = not query or any(
            query in str(
                row.get(field) or ""
            ).casefold()
            for field in searchable
        )

        phone_match = False

        if phone_query and "mobile_no" in contact_fields:

            phone_match = any(
                key in candidate
                for key in mobile_keys(query)
                for candidate in mobile_keys(
                    row.get("mobile_no")
                )
            )

        if not text_match and not phone_match:
            continue

        if not frappe.has_permission(
            "Customer",
            "read",
            doc=row.name,
            ignore_share_permissions=True,
        ):
            continue

        result.append(dict(row))

    output = pagination(
        result,
        page,
        page_size,
    )

    output["company"] = settings.company

    output["scope"] = (
        "Shared Customer master; "
        "financial data restricted to configured company"
    )

    return output


def invoice_summary(rows):

    currencies = {}

    overdue_count = 0

    open_count = 0

    unknown_due_date_count = 0

    current_date = today()

    for row in rows:

        outstanding = flt(
            row["outstanding_amount"]
        )

        if outstanding <= 0:

            continue

        open_count += 1

        currency = (
            row.get("party_account_currency")
            or "Unknown"
        )

        amounts = currencies.setdefault(
            currency,
            {
                "positive_outstanding": 0,
                "overdue_outstanding": 0,
                "not_due_outstanding": 0,
                "unknown_due_date_outstanding": 0,
            },
        )

        amounts["positive_outstanding"] += (
            outstanding
        )

        if not row.get("due_date"):

            unknown_due_date_count += 1

            amounts[
                "unknown_due_date_outstanding"
            ] += outstanding

        elif date_diff(
            current_date,
            row["due_date"],
        ) > 0:

            overdue_count += 1

            amounts[
                "overdue_outstanding"
            ] += outstanding

        else:

            amounts[
                "not_due_outstanding"
            ] += outstanding

    for values in currencies.values():

        for key in values:

            values[key] = flt(
                values[key], 2
            )

    return {
        "visible_invoices": len(rows),
        "outstanding_invoices": open_count,
        "overdue_invoices": overdue_count,
        "unknown_due_date_invoices":
            unknown_due_date_count,
        "amounts_by_currency": currencies,
        "basis": "Current invoice outstanding and invoice due date",
        "official_aging_report": False,
    }


def get_payment_summary(rows):

    current = today()

    receipts = [
        row for row in rows
        if row["payment_type"] == "Receive"
        and str(row["posting_date"]) <= current
        and row.get("is_opening") != "Yes"
    ]

    last = receipts[0] if receipts else None

    return {
        "visible_payment_entries": len(rows),
        "receipt_entries": len(receipts),
        "latest_receipt_date": (
            last["posting_date"]
            if last else None
        ),
        "latest_receipt_amount": (
            flt(last["base_received_amount"])
            if last else None
        ),
        "gross_receipts_base_currency": flt(
            sum(
                flt(row["base_received_amount"])
                for row in receipts
            ),
            2,
        ),
        "basis": (
            "Visible submitted Receive Payment Entries; "
            "excludes opening and future entries"
        ),
        "net_collections": False,
    }


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_overview(customer, company=None):

    settings = check_access()

    validate_customer(customer)

    currency = frappe.db.get_value(
        "Company",
        settings.company,
        "default_currency",
    )

    customers = frappe.get_list(
        "Customer",
        filters={"name": customer},
        fields=CUSTOMER_FIELDS,
        limit_page_length=1,
    )

    if not customers:

        deny()

    classification = classify_customer(
        customer,
        settings,
    )

    profile = get_unified_credit_profile(
        customer
    )

    # Reuse the authorized credit exposure engine.
    # Aggregate credit figures have a different
    # scope from individual visible documents.

    financial = {
        key: profile.get(key)
        for key in (
            "financial_outstanding",
            "sales_order_exposure",
            "delivery_exposure",
            "total_credit_exposure",
            "recovery_balance",
            "balance_difference",
        )
    }

    policy = {
        key: profile.get(key)
        for key in (
            "native_erpnext_limit",
            "permanent_approved_limit",
            "temporary_additional_limit",
            "temporary_expiry",
            "effective_approved_limit",
            "approved_credit_days",
            "policy_available_credit",
            "policy_status",
            "credit_hold",
            "hold_details",
            "payment_terms",
            "payment_terms_source",
            "policy_warnings",
        )
    }

    invoices = get_visible_section(
        settings,
        customer,
        "invoices",
    )

    payments = get_visible_section(
        settings,
        customer,
        "payments",
    )

    commitments = get_visible_section(
        settings,
        customer,
        "commitments",
    )

    followups = get_visible_section(
        settings,
        customer,
        "followups",
    )

    risk_accessible = frappe.has_permission(
        "Credit Risk Register",
        "read",
    )

    risk_rows = (
        risk_api.get_visible_records(
            settings,
            customer=customer,
            status="Open",
        )
        if risk_accessible
        else None
    )

    severity = None

    if risk_rows is not None:

        severity = (
            risk_rows[0]["severity"]
            if risk_rows else "No Open Risk"
        )

    return {
        "company": settings.company,
        "currency": currency,
        "calculated_on": now_datetime(),
        "customer": dict(customers[0]),
        "classification": classification,
        "financial": financial,
        "financial_scope": (
            "Company-level credit exposure engine"
        ),
        "policy": policy,
        "recovery": get_recovery_account(
            settings,
            customer,
        ),
        "invoices": {
            "accessible": invoices is not None,
            "summary": (
                invoice_summary(invoices)
                if invoices is not None
                else None
            ),
        },
        "payments": {
            "accessible": payments is not None,
            "summary": (
                get_payment_summary(payments)
                if payments is not None
                else None
            ),
        },
        "commitments": {
            "accessible": commitments is not None,
            "visible_count": (
                len(commitments)
                if commitments is not None
                else None
            ),
        },
        "followups": {
            "accessible": followups is not None,
            "visible_count": (
                len(followups)
                if followups is not None
                else None
            ),
        },
        "risk": {
            "accessible": bool(risk_accessible),
            "severity": severity,
            "open_conditions": (
                len(risk_rows)
                if risk_rows is not None
                else None
            ),
            "records": risk_rows,
        },
        "payment_matching_enabled": bool(
            settings.enable_payment_matching
        ),
        # Legacy flag describes this monitoring operation, not company sales policy.
        "sales_blocking_enabled": False,
        "enforcement_scope": "Monitoring operation only",
        "mode": "Monitoring",
    }


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_invoices(
    customer,
    page=1,
    page_size=25,
    outstanding_only=0,
    company=None,
):

    check_access()

    outstanding_only = (
        risk_api.validate_integer(
            outstanding_only,
            0,
            1,
            "outstanding only",
        )
    )

    filters = (
        {"outstanding_amount": [">", 0]}
        if outstanding_only
        else None
    )

    return section_response(
        customer,
        "invoices",
        page,
        page_size,
        filters,
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_payments(customer, page=1, page_size=25, company=None):

    return section_response(
        customer,
        "payments",
        page,
        page_size,
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_orders(customer, page=1, page_size=25, company=None):

    return section_response(
        customer,
        "orders",
        page,
        page_size,
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_deliveries(customer, page=1, page_size=25, company=None):

    return section_response(
        customer,
        "deliveries",
        page,
        page_size,
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_commitments(customer, page=1, page_size=25, company=None):

    return section_response(
        customer,
        "commitments",
        page,
        page_size,
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_followups(customer, page=1, page_size=25, company=None):

    return section_response(
        customer,
        "followups",
        page,
        page_size,
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_allocations(customer, page=1, page_size=25, company=None):

    return section_response(
        customer,
        "allocations",
        page,
        page_size,
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_risks(customer, page=1, page_size=25, company=None):

    check_access()

    validate_customer(customer)

    return risk_api.get_customer_risks(
        customer,
        status="All",
        page=page,
        page_size=page_size,
    )
