from payment_recovery.configuration.scope import company_endpoint
import frappe

from datetime import date, datetime
from math import isfinite

from frappe.utils import flt, today, getdate, now_datetime
from frappe.desk import query_report

from payment_recovery.customer360 import api
from payment_recovery.credit import risk_api


REPORT_NAME = "Accounts Receivable"

BUCKETS = tuple(
    "range" + str(i)
    for i in range(6)
)

BUCKET_LABELS = {
    "range0": "Before aging date",
    "range1": "0-30 days",
    "range2": "31-60 days",
    "range3": "61-90 days",
    "range4": "91-120 days",
    "range5": "121+ days",
}

MONEY_FIELDS = (
    "invoiced",
    "paid",
    "credit_note",
    "outstanding",
    *BUCKETS,
)

AGING_BASES = (
    "Due Date",
    "Posting Date",
)

IDENTITY_FIELDS = (
    "voucher_no",
    "voucher_type",
    "party",
    "party_type",
    "party_account",
    "posting_date",
    "due_date",
)


def deny():

    frappe.throw(
        "Receivable Aging: Access denied.",
        frappe.PermissionError,
    )


def invalid(message):

    frappe.throw(
        message,
        frappe.ValidationError,
    )


def validate_date(value=None):

    if value is None or value == "":

        return getdate(today())

    if isinstance(value, datetime):

        invalid("Invalid report date.")

    if isinstance(value, date):

        result = value

    elif isinstance(value, str):

        if len(value) != 10:

            invalid("Use YYYY-MM-DD for report date.")

        try:

            result = date.fromisoformat(value)

        except ValueError:

            invalid("Invalid report date.")

    else:

        invalid("Invalid report date.")

    if result > getdate(today()):

        invalid("Future report dates are not supported.")

    return result


def validate_options(
    report_date=None,
    basis="Due Date",
    payment_terms=0,
):

    report_date = validate_date(report_date)

    if basis not in AGING_BASES:

        invalid("Invalid aging basis.")

    payment_terms = risk_api.validate_integer(
        payment_terms,
        0,
        1,
        "payment terms",
    )

    return report_date, basis, payment_terms


def authorize(customer):

    settings = api.check_access()

    api.validate_customer(customer)

    report = query_report.get_report_doc(
        REPORT_NAME
    )

    if not frappe.has_permission(
        report.ref_doctype,
        "read",
    ):

        deny()

    return settings


def native_filters(
    company,
    customer,
    report_date,
    basis,
    payment_terms,
):

    return {
        "company": company,
        "report_date": str(report_date),
        "party_type": "Customer",
        "party": [customer],
        "ageing_based_on": basis,
        "age_as_on": "Report Date",
        "range": "30, 60, 90, 120",
        "based_on_payment_terms": payment_terms,
        "in_party_currency": 0,
        "group_by_party": 0,
        "ignore_accounts": 0,
        "show_future_payments": 0,
        "show_remarks": 0,
        "show_delivery_notes": 0,
        "show_sales_person": 0,
        "for_revaluation_journals": 0,
    }


def number(value):

    if value is None or value == "":

        return 0.0

    try:

        result = float(value)

    except (TypeError, ValueError, OverflowError):

        invalid("Unexpected native monetary value.")

    if not isfinite(result):

        invalid("Invalid native monetary value.")

    return result


def empty_value(value):

    return value is None or value == ""


def parse_native_response(result):

    if (
        not isinstance(result, dict)
        or "result" not in result
    ):

        invalid("Unexpected native report response.")

    raw_rows = result["result"]

    if not isinstance(raw_rows, (list, tuple)):

        invalid("Unexpected native report data.")

    columns = result.get("columns") or []

    fields = [
        column.get("fieldname")
        if isinstance(column, dict)
        else None
        for column in columns
    ]

    if (
        not all(fields)
        or len(fields) != len(set(fields))
    ):

        invalid("Unexpected native report columns.")

    required = set(IDENTITY_FIELDS) | {
        "currency",
        *MONEY_FIELDS,
    }

    if not required.issubset(fields):

        invalid("Required aging report columns missing.")

    rows = []

    total = None

    separators = 0

    for index, raw in enumerate(raw_rows):

        if raw is None or raw == []:

            separators += 1

            continue

        if isinstance(raw, dict):

            row = dict(raw)

        elif isinstance(raw, (list, tuple)):

            if len(raw) != len(fields):

                invalid("Unexpected report sequence length.")

            row = dict(zip(fields, raw))

        else:

            invalid("Unsupported native report row.")

        if all(
            empty_value(value)
            for value in row.values()
        ):

            separators += 1

            continue

        is_total = (
            isinstance(raw, (list, tuple))
            and index == len(raw_rows) - 1
            and all(
                empty_value(row.get(field))
                for field in IDENTITY_FIELDS
            )
            and not empty_value(row.get("outstanding"))
            and bool(result.get("add_total_row"))
            and not result.get("skip_total_row")
        )

        if is_total:

            if total is not None:

                invalid("Duplicate native total rows.")

            total = row

            continue

        if not row.get("voucher_no"):

            invalid("Unidentified native report row.")

        if empty_value(row.get("outstanding")):

            invalid("Native outstanding amount missing.")

        rows.append(row)

    if total is not None:

        for field in MONEY_FIELDS:

            calculated = sum(
                number(row.get(field))
                for row in rows
            )

            expected = number(total.get(field))

            if abs(flt(calculated - expected, 2)) > 0.01:

                invalid(
                    "Native report totals could not be reconciled."
                )

    return rows, {
        "voucher_rows": len(rows),
        "native_total_rows": int(total is not None),
        "separator_rows": separators,
        "raw_rows": len(raw_rows),
    }


def check_voucher_access(
    row,
    company,
    customer,
    account_cache,
    voucher_cache,
):

    if (
        row.get("party") != customer
        or row.get("party_type") != "Customer"
    ):

        deny()

    account = row.get("party_account")

    if not account:

        deny()

    if account not in account_cache:

        if not frappe.has_permission(
            "Account",
            "read",
            doc=account,
        ):

            deny()

        account_doc = frappe.get_doc(
            "Account",
            account,
        )

        if (
            account_doc.company != company
            or account_doc.account_type != "Receivable"
        ):

            deny()

        account_cache[account] = True

    doctype = row.get("voucher_type")
    name = row.get("voucher_no")

    if (
        not isinstance(doctype, str)
        or not isinstance(name, str)
        or not doctype
        or not name
    ):

        deny()

    key = (doctype, name)

    if key not in voucher_cache:

        if not frappe.db.exists("DocType", doctype):

            deny()

        if not frappe.has_permission(
            doctype,
            "read",
        ):

            deny()

        if not frappe.db.exists(doctype, name):

            deny()

        doc = frappe.get_doc(
            doctype,
            name,
        )

        doc.check_permission("read")

        if doc.get("company") != company:

            deny()

        if doc.docstatus != 1:

            deny()

        if doctype == "Sales Invoice":

            if doc.customer != customer:

                deny()

        elif doctype == "Payment Entry":

            if (
                doc.party_type != "Customer"
                or doc.party != customer
            ):

                deny()

        elif doctype == "Journal Entry":

            if not any(
                item.get("party_type") == "Customer"
                and item.get("party") == customer
                and item.get("account") == account
                for item in doc.get("accounts", [])
            ):

                deny()

        else:

            # Additional voucher types require
            # explicit compatibility review.
            deny()

        voucher_cache[key] = True

    # Validate the Journal Entry account even if
    # the same document appeared in another row.

    if doctype == "Journal Entry":

        doc = frappe.get_doc(doctype, name)

        if not any(
            item.get("party_type") == "Customer"
            and item.get("party") == customer
            and item.get("account") == account
            for item in doc.get("accounts", [])
        ):

            deny()


def normalize_row(row, report_date):

    outstanding = number(row["outstanding"])

    due_date = row.get("due_date")

    due_days = (
        (report_date - getdate(due_date)).days
        if due_date
        else None
    )

    if outstanding < 0:

        if row["voucher_type"] == "Payment Entry":

            classification = "Payment Credit"

        elif row["voucher_type"] == "Sales Invoice":

            classification = "Invoice Credit"

        else:

            classification = "Journal Credit"

    elif outstanding > 0:

        classification = "Receivable"

    else:

        classification = "Zero Balance"

    return {
        "voucher_type": row["voucher_type"],
        "voucher_no": row["voucher_no"],
        "party_account": row["party_account"],
        "posting_date": row["posting_date"],
        "due_date": due_date or None,
        "currency": row["currency"],
        "invoiced": number(row.get("invoiced")),
        "paid": number(row.get("paid")),
        "credit_note": number(row.get("credit_note")),
        "outstanding": outstanding,
        "age": row.get("age"),
        "days_past_due": (
            max(due_days, 0)
            if due_days is not None
            else None
        ),
        "is_overdue": (
            outstanding > 0
            and due_days is not None
            and due_days > 0
        ),
        "classification": classification,
        "buckets": {
            field: number(row.get(field))
            for field in BUCKETS
        },
    }


def load_aging(
    customer,
    report_date=None,
    basis="Due Date",
    payment_terms=0,
):

    settings = authorize(customer)

    report_date, basis, payment_terms = validate_options(
        report_date,
        basis,
        payment_terms,
    )

    company = settings.company

    currency = frappe.db.get_value(
        "Company",
        company,
        "default_currency",
    )

    result = query_report.run(
        report_name=REPORT_NAME,
        filters=native_filters(
            company,
            customer,
            report_date,
            basis,
            payment_terms,
        ),
        ignore_prepared_report=True,
        are_default_filters=False,
    )

    rows, structure = parse_native_response(
        result
    )

    account_cache = {}

    voucher_cache = {}

    normalized = []

    for row in rows:

        check_voucher_access(
            row,
            company,
            customer,
            account_cache,
            voucher_cache,
        )

        if row.get("currency") != currency:

            invalid(
                "Mixed-currency aging requires additional validation."
            )

        if (
            not row.get("posting_date")
            or getdate(row["posting_date"]) > report_date
        ):

            invalid("Unexpected native posting date.")

        normalized.append(
            normalize_row(row, report_date)
        )

    return {
        "company": company,
        "customer": customer,
        "currency": currency,
        "report_date": str(report_date),
        "aging_basis": basis,
        "payment_terms": payment_terms,
        "source": REPORT_NAME,
        "scope": "Authorized native report rows",
        "calculated_on": now_datetime(),
        "structure": structure,
        "records": normalized,
    }


def summarize(rows):

    positive = [
        row for row in rows
        if row["outstanding"] > 0
    ]

    credits = [
        row for row in rows
        if row["outstanding"] < 0
    ]

    def total(items):

        return flt(
            sum(
                row["outstanding"]
                for row in items
            ),
            2,
        )

    positive_total = total(positive)

    credit_total = total(credits)

    net_total = total(rows)

    overdue = total([
        row for row in positive
        if row["is_overdue"]
    ])

    not_due = total([
        row for row in positive
        if row["due_date"]
        and not row["is_overdue"]
    ])

    unknown_due = total([
        row for row in positive
        if not row["due_date"]
    ])

    buckets = []

    for field in BUCKETS:

        pos = flt(
            sum(
                row["buckets"][field]
                for row in positive
            ),
            2,
        )

        neg = flt(
            sum(
                row["buckets"][field]
                for row in credits
            ),
            2,
        )

        buckets.append({
            "key": field,
            "label": BUCKET_LABELS[field],
            "positive": pos,
            "credit": neg,
            "net": flt(pos + neg, 2),
        })

    payment_credit = total([
        row for row in credits
        if row["classification"] == "Payment Credit"
    ])

    invoice_credit = total([
        row for row in credits
        if row["classification"] == "Invoice Credit"
    ])

    journal_credit = total([
        row for row in credits
        if row["classification"] == "Journal Credit"
    ])

    unique_vouchers = {
        (
            row["voucher_type"],
            row["voucher_no"],
        )
        for row in rows
    }

    overdue_vouchers = {
        (
            row["voucher_type"],
            row["voucher_no"],
        )
        for row in positive
        if row["is_overdue"]
    }

    oldest_due = min(
        (
            getdate(row["due_date"])
            for row in positive
            if row["is_overdue"]
        ),
        default=None,
    )

    bucket_difference = flt(
        net_total - sum(
            bucket["net"]
            for bucket in buckets
        ),
        2,
    )

    return {
        "positive_outstanding": positive_total,
        "negative_credit": credit_total,
        "total_credit_amount": flt(-credit_total, 2),
        "net_receivable": net_total,
        "positive_overdue": overdue,
        "positive_not_due": not_due,
        "positive_unknown_due": unknown_due,
        "payment_credit": flt(-payment_credit, 2),
        "invoice_credit": flt(-invoice_credit, 2),
        "journal_credit": flt(-journal_credit, 2),
        "voucher_count": len(unique_vouchers),
        "report_row_count": len(rows),
        "positive_rows": len(positive),
        "credit_rows": len(credits),
        "overdue_voucher_count": len(overdue_vouchers),
        "oldest_overdue_date": oldest_due,
        "maximum_overdue_days": max(
            (
                row["days_past_due"]
                for row in positive
                if row["days_past_due"] is not None
            ),
            default=0,
        ),
        "bucket_difference": bucket_difference,
        "buckets_reconciled": (
            abs(bucket_difference) <= 0.01
        ),
        "buckets": buckets,
    }


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_aging_summary(
    customer,
    report_date=None,
    basis="Due Date",
    payment_terms=0,
    company=None,
):

    data = load_aging(
        customer,
        report_date,
        basis,
        payment_terms,
    )

    rows = data.pop("records")

    data["summary"] = summarize(rows)

    data["sales_blocking_enabled"] = False

    return data


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_aging_records(
    customer,
    report_date=None,
    basis="Due Date",
    payment_terms=0,
    record_type="All",
    page=1,
    page_size=25,
    company=None,
):

    authorize(customer)

    page, page_size = api.validate_pagination(
        page,
        page_size,
    )

    if record_type not in (
        "All",
        "Receivables",
        "Overdue",
        "Credits",
    ):

        invalid("Invalid aging record type.")

    data = load_aging(
        customer,
        report_date,
        basis,
        payment_terms,
    )

    rows = data.pop("records")

    if record_type == "Receivables":

        rows = [
            row for row in rows
            if row["outstanding"] > 0
        ]

    elif record_type == "Overdue":

        rows = [
            row for row in rows
            if row["is_overdue"]
        ]

    elif record_type == "Credits":

        rows = [
            row for row in rows
            if row["outstanding"] < 0
        ]

    rows.sort(
        key=lambda row: (
            not row["is_overdue"],
            -(row["days_past_due"] or 0),
            str(row["posting_date"]),
            row["voucher_type"],
            row["voucher_no"],
            str(row["due_date"] or ""),
        )
    )

    result = api.pagination(
        rows,
        page,
        page_size,
    )

    result.update(data)

    result["record_type"] = record_type

    result["filtered_summary"] = summarize(rows)

    return result


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_unallocated_credits(
    customer,
    report_date=None,
    basis="Due Date",
    payment_terms=0,
    page=1,
    page_size=25,
    company=None,
):

    result = get_aging_records(
        customer=customer,
        report_date=report_date,
        basis=basis,
        payment_terms=payment_terms,
        record_type="Credits",
        page=page,
        page_size=page_size,
    )

    result["credit_basis"] = (
        "Negative outstanding vouchers in the native AR report. "
        "Payment, invoice and journal credits are classified separately."
    )

    return result


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_aging_reconciliation(
    customer,
    report_date=None,
    basis="Due Date",
    payment_terms=0,
    company=None,
):

    # Raw company-wide ledger totals are deliberately
    # restricted to Administrator in this first version.

    if frappe.session.user != "Administrator":

        deny()

    data = get_aging_summary(
        customer,
        report_date,
        basis,
        payment_terms,
    )

    company = data["company"]

    as_of = data["report_date"]

    ple = frappe.db.sql(
        """
        SELECT COALESCE(SUM(p.amount), 0)
        FROM `tabPayment Ledger Entry` p
        INNER JOIN `tabAccount` a
            ON a.name = p.account
        WHERE p.company = %s
            AND p.party_type = 'Customer'
            AND p.party = %s
            AND p.delinked = 0
            AND p.posting_date <= %s
            AND a.company = p.company
            AND a.account_type = 'Receivable'
        """,
        (company, customer, as_of),
    )[0][0]

    gl = frappe.db.sql(
        """
        SELECT COALESCE(SUM(g.debit - g.credit), 0)
        FROM `tabGL Entry` g
        INNER JOIN `tabAccount` a
            ON a.name = g.account
        WHERE g.company = %s
            AND g.party_type = 'Customer'
            AND g.party = %s
            AND g.is_cancelled = 0
            AND g.posting_date <= %s
            AND a.company = g.company
            AND a.account_type = 'Receivable'
        """,
        (company, customer, as_of),
    )[0][0]

    native = data["summary"]["net_receivable"]

    ple = flt(ple, 2)
    gl = flt(gl, 2)

    ar_difference = flt(native - ple, 2)

    ledger_difference = flt(ple - gl, 2)

    data["reconciliation"] = {
        "native_receivable": native,
        "payment_ledger": ple,
        "general_ledger": gl,
        "native_minus_ple": ar_difference,
        "ple_minus_gl": ledger_difference,
        "reconciled": (
            abs(ar_difference) <= 0.01
            and abs(ledger_difference) <= 0.01
            and data["summary"]["buckets_reconciled"]
        ),
        "tolerance": 0.01,
        "scope": "Administrator ledger reconciliation",
    }

    return data
