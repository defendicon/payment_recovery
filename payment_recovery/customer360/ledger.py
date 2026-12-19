from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import frappe

from frappe.utils import getdate, today

from payment_recovery.customer360 import api


TOLERANCE = Decimal("0.01")

MAX_LEDGER_ROWS = 20000

SUPPORTED_VOUCHERS = frozenset({
    "Sales Invoice",
    "Payment Entry",
    "Journal Entry",
})

GL_FIELDS = [
    "name",
    "company",
    "posting_date",
    "creation",
    "account",
    "party_type",
    "party",
    "voucher_type",
    "voucher_no",
    "debit",
    "credit",
    "account_currency",
    "is_opening",
    "is_cancelled",
    "finance_book",
]


def validate_date(value, label):

    if isinstance(value, datetime):

        value = value.date()

    if isinstance(value, date):

        return value

    if not isinstance(value, str):

        frappe.throw("Invalid " + label)

    try:

        parsed = date.fromisoformat(value)

    except (TypeError, ValueError):

        frappe.throw("Invalid " + label)

    if parsed.isoformat() != value:

        frappe.throw("Invalid " + label)

    return parsed


def validate_period(from_date, to_date):

    start = validate_date(
        from_date, "from date"
    )

    end = validate_date(
        to_date, "to date"
    )

    if start > end:

        frappe.throw(
            "From date must not exceed to date."
        )

    if end > getdate(today()):

        frappe.throw(
            "Future statement dates are not supported."
        )

    return start, end


def decimal_amount(value):

    if value is None or isinstance(value, bool):

        frappe.throw("Invalid ledger amount.")

    try:

        amount = Decimal(str(value))

    except (InvalidOperation, TypeError, ValueError):

        frappe.throw("Invalid ledger amount.")

    if not amount.is_finite():

        frappe.throw(
            "Non-finite ledger amount."
        )

    return amount


def fields_readable(doctype, required, parenttype=None):

    permitted = set(
        frappe.get_meta(
            doctype
        ).get_permitted_fieldnames(
            parenttype=parenttype,
            user=frappe.session.user,
            permission_type="read",
        )
    )

    # PR GL STANDARD FIELD PERMISSIONS V1

    meta = frappe.get_meta(doctype)

    system_fields = {
        field
        for field in ("name", "creation")
        if not meta.get_field(field)
    }

    required_docfields = (
        set(required) - system_fields
    )

    return required_docfields.issubset(
        permitted
    )


def table_readable(doctype, fieldname, child_fields):
    """Authorize a Table using its permlevel and the child's scalar fields.

    Frappe intentionally excludes Table fields from permitted scalar fieldnames.
    Parent document permission must still be checked by the caller. Shares do not
    grant missing field-level access here.
    """
    meta = frappe.get_meta(doctype)
    field = meta.get_field(fieldname)
    return bool(
        field
        and field.fieldtype == "Table"
        and field.options
        and (field.permlevel or 0) in meta.get_permlevel_access(
            "read", user=frappe.session.user
        )
        and fields_readable(field.options, child_fields, parenttype=doctype)
    )


def authorize(customer):

    settings = api.check_access()

    api.validate_customer(customer)

    for doctype in (
        "GL Entry",
        "Account",
    ):

        if not frappe.has_permission(
            doctype,
            "read",
        ):

            api.deny()

    if not fields_readable(
        "GL Entry",
        GL_FIELDS,
    ):

        api.deny()

    if not fields_readable(
        "Account",
        {
            "company",
            "account_type",
            "account_currency",
            "is_group",
        },
    ):

        api.deny()

    return settings


def get_receivable_accounts(company):

    expected = set(
        frappe.get_all(
            "Account",
            filters={
                "company": company,
                "account_type": "Receivable",
                "is_group": 0,
            },
            pluck="name",
            limit_page_length=0,
        )
    )

    visible = frappe.get_list(
        "Account",
        filters={
            "company": company,
            "account_type": "Receivable",
            "is_group": 0,
        },
        fields=[
            "name",
            "account_currency",
        ],
        limit_page_length=0,
    )

    if expected != {
        row.name for row in visible
    }:

        api.deny()

    if not expected:

        frappe.throw(
            "No company receivable accounts found."
        )

    return visible


def check_voucher_access(row, company, customer, cache):

    key = (
        row["voucher_type"],
        row["voucher_no"],
    )

    if key[0] not in SUPPORTED_VOUCHERS:

        frappe.throw(
            "Unsupported accounting voucher type."
        )

    if key not in cache:

        if not frappe.has_permission(
            key[0], "read"
        ):

            api.deny()

        if not frappe.db.exists(*key):

            api.deny()

        doc = frappe.get_doc(*key)

        if (
            doc.company != company
            or doc.docstatus != 1
            or not frappe.has_permission(
                key[0], "read", doc=doc
            )
        ):

            api.deny()

        required = {
            "company",
            "posting_date",
        }

        if key[0] == "Sales Invoice":

            required.add("customer")

            if doc.customer != customer:

                api.deny()

        elif key[0] == "Payment Entry":

            required.update({
                "party_type",
                "party",
            })

            if (
                doc.party_type != "Customer"
                or doc.party != customer
            ):

                api.deny()

        elif key[0] == "Journal Entry":

            if not table_readable(
                "Journal Entry",
                "accounts",
                {
                    "account",
                    "party_type",
                    "party",
                },
            ):

                api.deny()

        if not fields_readable(
            key[0], required
        ):

            api.deny()

        cache[key] = doc

    doc = cache[key]

    if key[0] == "Journal Entry":

        if not any(
            line.account == row["account"]
            and line.party_type == "Customer"
            and line.party == customer
            for line in doc.accounts
        ):

            api.deny()


def consolidate_payments(rows):
    """Combine verified splits at the first occurrence of each payment."""
    payments = {}
    result = []
    for row in rows:
        if row["voucher_type"] != "Payment Entry":
            result.append(row)
            continue

        key = (row["voucher_no"], row["posting_date"], row["account"], row["is_opening"])
        if key not in payments:
            payments[key] = row
            result.append(row)
            continue

        payment = payments[key]
        payment["debit"] += row["debit"]
        payment["credit"] += row["credit"]
        # Retain all source identities for the statement fingerprint.
        payment.setdefault("gl_entries", [payment["gl_entry"]]).append(row["gl_entry"])

    return result


def calculate_statement(rows, from_date, to_date, payment_view="detailed"):

    start, end = validate_period(
        from_date, to_date
    )

    opening = Decimal("0")

    total_debit = Decimal("0")

    total_credit = Decimal("0")

    period = []

    identities = set()

    for source in rows:

        row = dict(source)

        identity = row["name"]

        if not identity or identity in identities:

            frappe.throw(
                "Duplicate or invalid GL identity."
            )

        identities.add(identity)

        posting = validate_date(
            row["posting_date"],
            "posting date",
        )

        if posting > end:

            frappe.throw(
                "Ledger row exceeds statement date."
            )

        if row["is_opening"] not in ("Yes", "No"):

            frappe.throw(
                "Invalid opening entry classification."
            )

        debit = decimal_amount(row["debit"])

        credit = decimal_amount(row["credit"])

        if posting < start:

            opening += debit - credit

        else:

            period.append({
                "gl_entry": identity,
                "posting_date": posting.isoformat(),
                "creation": str(row["creation"]),
                "account": row["account"],
                "voucher_type": row["voucher_type"],
                "voucher_no": row["voucher_no"],
                "is_opening": row["is_opening"],
                "debit": debit,
                "credit": credit,
            })

    period.sort(
        key=lambda row: (
            row["posting_date"],
            row["creation"],
            row["gl_entry"],
        )
    )

    if payment_view == "consolidated":
        period = consolidate_payments(period)
    elif payment_view != "detailed":
        frappe.throw("Invalid payment view.")

    balance = opening

    for row in period:

        total_debit += row["debit"]

        total_credit += row["credit"]

        balance += (
            row["debit"]
            - row["credit"]
        )

        row["balance"] = float(balance)

        row["debit"] = float(row["debit"])

        row["credit"] = float(row["credit"])

        row.pop("creation")

    return {
        "summary": {
            "opening_balance": float(opening),
            "total_debit": float(total_debit),
            "total_credit": float(total_credit),
            "closing_balance": float(balance),
            "transaction_rows": len(period),
        },
        "records": period,
    }


def load_statement(customer, from_date, to_date, payment_view="detailed"):

    settings = authorize(customer)

    # An omitted start requests all history. Resolve it only after verifying
    # the same GL rows used to calculate the statement.
    start, end = validate_period(to_date if from_date is None else from_date, to_date)

    company = settings.company

    currency = frappe.db.get_value(
        "Company",
        company,
        "default_currency",
    )

    finance_book = frappe.db.get_value(
        "Company",
        company,
        "default_finance_book",
    ) or ""

    accounts = get_receivable_accounts(company)

    account_names = {
        row.name for row in accounts
    }

    filters = {
        "company": company,
        "party_type": "Customer",
        "party": customer,
        "account": [
            "in", sorted(account_names)
        ],
        "posting_date": ["<=", end],
        "is_cancelled": 0,
    }

    # Raw scoped identities are used internally
    # to detect incomplete permission coverage.
    # Hidden identities are never returned.

    expected = frappe.get_all(
        "GL Entry",
        filters=filters,
        fields=["name", "finance_book"],
        limit_page_length=MAX_LEDGER_ROWS + 1,
    )

    if len(expected) > MAX_LEDGER_ROWS:

        frappe.throw(
            "Ledger exceeds supported statement size."
        )

    expected_names = {
        row.name
        for row in expected
        if (row.finance_book or "") in (
            "",
            finance_book,
        )
    }

    if expected_names:

        rows = frappe.get_list(
            "GL Entry",
            filters={
                **filters,
                "name": [
                    "in", sorted(expected_names)
                ],
            },
            fields=GL_FIELDS,
            limit_page_length=MAX_LEDGER_ROWS + 1,
        )

    else:

        rows = []

    if {
        row.name for row in rows
    } != expected_names:

        api.deny()

    account_map = {
        row.name: row
        for row in accounts
    }

    verified_accounts = set()

    voucher_cache = {}

    for row in rows:

        if (
            row.company != company
            or row.party != customer
            or row.party_type != "Customer"
            or row.account not in account_map
            or row.is_cancelled
            or getdate(row.posting_date) > end
            or (row.finance_book or "") not in (
                "", finance_book
            )
        ):

            api.deny()

        if (
            row.account_currency != currency
            or account_map[
                row.account
            ].account_currency != currency
        ):

            frappe.throw(
                "Foreign currency ledger requires review."
            )

        if row.account not in verified_accounts:

            account = frappe.get_doc(
                "Account",
                row.account,
            )

            if not frappe.has_permission(
                "Account", "read", doc=account
            ):

                api.deny()

            verified_accounts.add(row.account)

        if not frappe.has_permission(
            "GL Entry",
            "read",
            doc=row.name,
        ):

            api.deny()

        check_voucher_access(
            row,
            company,
            customer,
            voucher_cache,
        )

    if from_date is None:
        start = min((getdate(row.posting_date) for row in rows), default=end)

    statement = calculate_statement(
        rows,
        start,
        end,
        payment_view,
    )

    return {
        "company": company,
        "customer": customer,
        "currency": currency,
        "from_date": start.isoformat(),
        "to_date": end.isoformat(),
        "finance_book": finance_book,
        "scope": "Company receivable accounts",
        "opening_policy": "Strict posting date",
        "source": "GL Entry",
        "verified_source_rows": len(rows),
        "permission_coverage_verified": True,
        **statement,
    }
