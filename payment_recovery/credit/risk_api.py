from payment_recovery.configuration.scope import company_endpoint
import frappe

from collections import Counter

from frappe.utils import cint, flt, now_datetime

from payment_recovery.credit.exposure import (
    check_credit_access,
)

from payment_recovery.credit.api import (
    get_dashboard,
)


DOCTYPE = "Credit Risk Register"

SEVERITIES = (
    "Critical",
    "High",
    "Warning",
    "Review",
)

STATUSES = (
    "Open",
    "Resolved",
)

SEVERITY_RANK = {
    "Critical": 4,
    "High": 3,
    "Warning": 2,
    "Review": 1,
}

FIELDS = [
    "name",
    "company",
    "customer",
    "customer_name",
    "currency",
    "assigned_user",
    "risk_code",
    "severity",
    "risk_status",
    "risk_message",
    "credit_exposure",
    "effective_approved_limit",
    "has_approved_limit",
    "risk_amount",
    "risk_amount_available",
    "first_detected_on",
    "last_detected_on",
    "last_reopened_on",
    "resolved_on",
    "occurrence_count",
    "resolution_reason",
]


def deny():

    frappe.throw(
        "Credit Risk Register: Access denied.",
        frappe.PermissionError,
    )


def check_risk_access():

    settings = check_credit_access()

    if not frappe.has_permission(
        DOCTYPE, "read"
    ):

        deny()

    return settings


def check_customer_access(customer):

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


def validate_choice(value, choices, label):

    if value in (None, "", "All"):

        return None

    if (
        not isinstance(value, str)
        or value not in choices
    ):

        frappe.throw(
            "Invalid " + label + "."
        )

    return value


def validate_integer(value, minimum, maximum, label):

    if isinstance(value, bool):

        frappe.throw("Invalid " + label + ".")

    raw = str(value).strip()

    if not raw.isascii() or not raw.isdigit():

        frappe.throw("Invalid " + label + ".")

    if len(raw) > 10:

        frappe.throw("Invalid " + label + ".")

    number = int(raw)

    if not minimum <= number <= maximum:

        frappe.throw("Invalid " + label + ".")

    return number


def normalize_record(row):

    result = dict(row)

    if not cint(result.get("has_approved_limit")):

        result["effective_approved_limit"] = None

    if not cint(result.get("risk_amount_available")):

        result["risk_amount"] = None

    return result


def get_visible_records(
    settings,
    customer=None,
    status=None,
    severity=None,
    risk_code=None,
):

    filters = {
        "company": settings.company,
    }

    if customer:

        check_customer_access(customer)

        filters["customer"] = customer

    status = validate_choice(
        status, STATUSES, "risk status"
    )

    severity = validate_choice(
        severity, SEVERITIES, "severity"
    )

    if status:

        filters["risk_status"] = status

    if severity:

        filters["severity"] = severity

    if risk_code:

        if (
            not isinstance(risk_code, str)
            or len(risk_code) > 100
        ):

            frappe.throw("Invalid risk code.")

        filters["risk_code"] = risk_code

    rows = frappe.get_list(
        DOCTYPE,
        filters=filters,
        fields=FIELDS,
        order_by="last_detected_on desc, name asc",
        limit_page_length=0,
    )

    # Additional permission check prevents a shared
    # risk document from bypassing customer scope.

    permitted = {}

    visible = []

    for row in rows:

        if row.company != settings.company:

            continue

        if row.customer not in permitted:

            permitted[row.customer] = bool(
                frappe.has_permission(
                    "Customer",
                    "read",
                    doc=row.customer,
                )
            )

        if permitted[row.customer]:

            visible.append(
                normalize_record(row)
            )

    # Stable sort: highest severity first,
    # then latest detection and record name.

    visible.sort(
        key=lambda row: SEVERITY_RANK.get(
            row["severity"], 0
        ),
        reverse=True,
    )

    return visible


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_risk_summary(company=None):

    settings = check_risk_access()

    rows = get_visible_records(settings)

    open_rows = [
        row for row in rows
        if row["risk_status"] == "Open"
    ]

    resolved_rows = [
        row for row in rows
        if row["risk_status"] == "Resolved"
    ]

    severity_counts = Counter(
        row["severity"]
        for row in open_rows
    )

    risk_counts = Counter(
        row["risk_code"]
        for row in open_rows
    )

    customer_risks = {}

    for row in open_rows:

        customer = row["customer"]

        existing = customer_risks.get(customer)

        if (
            not existing
            or SEVERITY_RANK.get(
                row["severity"], 0
            )
            > SEVERITY_RANK.get(
                existing, 0
            )
        ):

            customer_risks[customer] = (
                row["severity"]
            )

    customer_counts = Counter(
        customer_risks.values()
    )

    # PR AGING REPORTING V1

    from payment_recovery.credit.aging_reporting import (
        summarize_aging_records,
    )

    aging_summary = summarize_aging_records(
        open_rows
    )

    latest_detection = max(
        (
            row["last_detected_on"]
            for row in rows
            if row.get("last_detected_on")
        ),
        default=None,
    )

    return {
        "company": settings.company,
        "currency": frappe.db.get_value(
            "Company",
            settings.company,
            "default_currency",
        ),
        "mode": "Monitoring",
        "source": "Persistent Risk Register",
        "calculated_on": now_datetime(),
        "latest_detection": latest_detection,
        "automation_enabled": bool(
            settings.enable_credit_automation
        ),
        "sales_blocking_enabled": False,
        "summary": {
            "total_records": len(rows),
            "open_records": len(open_rows),
            "resolved_records": len(resolved_rows),
            "customers_at_risk": len(customer_risks),
        },
        "severity_counts": {
            severity: severity_counts[severity]
            for severity in SEVERITIES
        },
        "customer_severity_counts": {
            severity: customer_counts[severity]
            for severity in SEVERITIES
        },
        "risk_counts": dict(risk_counts),
        "customer_risks": customer_risks,
        "aging_summary": aging_summary,
        "aging_enabled": bool(
            settings.enable_aging_risk
        ),
        "aging_automation_enabled": bool(
            settings.enable_aging_risk
            and settings.enable_credit_automation
            and settings.enable_credit_risk_register
        ),
    }


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_risk_records(
    status="Open",
    severity=None,
    customer=None,
    risk_code=None,
    search=None,
    page=1,
    page_size=25,
    company=None,
):

    settings = check_risk_access()

    page = validate_integer(
        page, 1, 100000, "page number"
    )

    page_size = validate_integer(
        page_size, 1, 100, "page size"
    )

    if search is not None:

        if (
            not isinstance(search, str)
            or len(search) > 140
        ):

            frappe.throw("Invalid search.")

    rows = get_visible_records(
        settings,
        customer=customer,
        status=status,
        severity=severity,
        risk_code=risk_code,
    )

    if search and search.strip():

        query = search.strip().casefold()

        rows = [
            row for row in rows
            if any(
                query in str(
                    row.get(field) or ""
                ).casefold()
                for field in (
                    "customer",
                    "customer_name",
                    "risk_code",
                    "risk_message",
                    "name",
                )
            )
        ]

    total = len(rows)

    start = (page - 1) * page_size

    return {
        "company": settings.company,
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


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_customer_risks(
    customer,
    status="All",
    page=1,
    page_size=25,
    company=None,
):

    check_risk_access()

    check_customer_access(customer)

    return get_risk_records(
        customer=customer,
        status=status,
        page=page,
        page_size=page_size,
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_risk_details(name, company=None):

    settings = check_risk_access()

    if (
        not isinstance(name, str)
        or not name
        or len(name) > 140
    ):

        frappe.throw("Invalid risk record.")

    rows = frappe.get_list(
        DOCTYPE,
        filters={
            "name": name,
            "company": settings.company,
        },
        fields=FIELDS,
        limit_page_length=1,
    )

    if not rows:

        deny()

    check_customer_access(
        rows[0].customer
    )

    doc = frappe.get_doc(
        DOCTYPE, name
    )

    doc.check_permission("read")

    if doc.company != settings.company:

        deny()

    return normalize_record(rows[0])


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_top_exposure(limit=10, company=None):

    settings = check_risk_access()

    limit = validate_integer(
        limit, 1, 25, "customer limit"
    )

    dashboard = get_dashboard()

    risks = get_visible_records(
        settings,
        status="Open",
    )

    severity_by_customer = {}

    risk_counts = Counter()

    for row in risks:

        customer = row["customer"]

        risk_counts[customer] += 1

        severity = row["severity"]

        previous = severity_by_customer.get(
            customer
        )

        if (
            SEVERITY_RANK.get(severity, 0)
            > SEVERITY_RANK.get(previous, 0)
        ):

            severity_by_customer[customer] = (
                severity
            )

    result = []

    for row in dashboard["customers"]:

        if flt(row["total_credit_exposure"]) <= 0:

            continue

        customer = row["customer"]

        if not frappe.has_permission(
            "Customer",
            "read",
            doc=customer,
        ):

            continue

        result.append({
            "customer": customer,
            "customer_name": row["customer_name"],
            "financial_outstanding":
                row["financial_outstanding"],
            "sales_order_exposure":
                row["sales_order_exposure"],
            "delivery_exposure":
                row["delivery_exposure"],
            "total_credit_exposure":
                row["total_credit_exposure"],
            "effective_approved_limit":
                row["effective_approved_limit"],
            "policy_status":
                row["policy_status"],
            "severity": severity_by_customer.get(
                customer, "Normal"
            ),
            "open_risk_count":
                risk_counts[customer],
        })

    result.sort(
        key=lambda row: (
            -flt(row["total_credit_exposure"]),
            row["customer"],
        )
    )

    return {
        "company": settings.company,
        "currency": dashboard["currency"],
        "eligible_positive_exposure_customers":
            len(result),
        "positive_exposure": flt(
            sum(
                row["total_credit_exposure"]
                for row in result
            ),
            2,
        ),
        "customers": result[:limit],
    }
