import hashlib
import json

from decimal import Decimal

from payment_recovery.configuration.scope import company_endpoint
import frappe

from frappe.utils import (
    today,
    getdate,
    add_months,
    now_datetime,
)

from payment_recovery.customer360 import (
    api,
    ledger,
)


VOUCHER_FILTERS = frozenset({
    "All",
    "Sales Invoice",
    "Payment Entry",
    "Journal Entry",
})

OPENING_FILTERS = frozenset({
    "All",
    "Opening Entries",
    "Regular Entries",
})

MAX_SEARCH_LENGTH = 140


def validate_filters(
    voucher_type="All",
    opening_filter="All",
    search="",
):

    if (
        not isinstance(voucher_type, str)
        or voucher_type not in VOUCHER_FILTERS
    ):

        frappe.throw("Invalid voucher type.")

    if (
        not isinstance(opening_filter, str)
        or opening_filter not in OPENING_FILTERS
    ):

        frappe.throw("Invalid opening entry filter.")

    if (
        not isinstance(search, str)
        or len(search) > MAX_SEARCH_LENGTH
    ):

        frappe.throw("Invalid voucher search.")

    return {
        "voucher_type": voucher_type,
        "opening_filter": opening_filter,
        "search": search.strip(),
    }


def filter_records(rows, filters):

    selected = []

    search = filters["search"].casefold()

    for row in rows:

        if (
            filters["voucher_type"] != "All"
            and row["voucher_type"]
                != filters["voucher_type"]
        ):

            continue

        if (
            filters["opening_filter"]
                == "Opening Entries"
            and row["is_opening"] != "Yes"
        ):

            continue

        if (
            filters["opening_filter"]
                == "Regular Entries"
            and row["is_opening"] != "No"
        ):

            continue

        if search and search not in str(
            row["voucher_no"]
        ).casefold():

            continue

        selected.append(row)

    return selected


def summarize_selection(rows):

    debit = sum(
        (
            ledger.decimal_amount(row["debit"])
            for row in rows
        ),
        Decimal("0"),
    )

    credit = sum(
        (
            ledger.decimal_amount(row["credit"])
            for row in rows
        ),
        Decimal("0"),
    )

    vouchers = {
        (
            row["voucher_type"],
            row["voucher_no"],
        )
        for row in rows
    }

    return {
        "transaction_rows": len(rows),
        "unique_vouchers": len(vouchers),
        "total_debit": float(debit),
        "total_credit": float(credit),
        "net_movement": float(debit - credit),
        "opening_entry_rows": sum(
            row["is_opening"] == "Yes"
            for row in rows
        ),
    }


def statement_fingerprint(statement):

    payload = {
        key: statement[key]
        for key in [
            "company",
            "customer",
            "currency",
            "from_date",
            "to_date",
            "finance_book",
            "summary",
            "records",
        ]
    }

    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
        allow_nan=False,
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def validate_fingerprint(value):

    if value is None or value == "":

        return None

    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(
            char not in "0123456789abcdef"
            for char in value
        )
    ):

        frappe.throw(
            "Invalid statement fingerprint."
        )

    return value


def build_response(
    statement,
    filters,
    page,
    page_size,
    expected_fingerprint=None,
):

    fingerprint = statement_fingerprint(
        statement
    )

    if (
        expected_fingerprint
        and expected_fingerprint != fingerprint
    ):

        return {
            "status": "STATEMENT_CHANGED",
            "refresh_required": True,
            "records": [],
        }

    rows = statement["records"]

    selected = filter_records(
        rows,
        filters,
    )

    selection = summarize_selection(
        selected
    )

    paging = api.pagination(
        selected,
        page,
        page_size,
    )

    voucher_types = sorted({
        row["voucher_type"]
        for row in rows
    })

    return {
        "status": "SUCCESS",
        "accessible": True,
        "refresh_required": False,
        "company": statement["company"],
        "customer": statement["customer"],
        "currency": statement["currency"],
        "from_date": statement["from_date"],
        "to_date": statement["to_date"],
        "finance_book": statement["finance_book"],
        "source": statement["source"],
        "scope": statement["scope"],
        "opening_policy": statement[
            "opening_policy"
        ],
        "permission_coverage_verified":
            statement[
                "permission_coverage_verified"
            ],
        "verified_source_rows": statement[
            "verified_source_rows"
        ],
        "summary": statement["summary"],
        "filtered_summary": selection,
        "filters": filters,
        "available_voucher_types":
            voucher_types,
        "statement_fingerprint":
            fingerprint,
        "running_balance_scope":
            "Full chronological statement",
        "totals_scope":
            "Unfiltered statement period",
        "calculated_on": now_datetime(),
        **paging,
    }


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_statement(
    customer,
    from_date=None,
    to_date=None,
    voucher_type="All",
    opening_filter="All",
    search="",
    page=1,
    page_size=25,
    expected_fingerprint=None,
    company=None,
):

    ledger.authorize(customer)

    page, page_size = (
        api.validate_pagination(
            page,
            page_size,
        )
    )

    filters = validate_filters(
        voucher_type,
        opening_filter,
        search,
    )

    fingerprint = validate_fingerprint(
        expected_fingerprint
    )

    if to_date is None or to_date == "":

        to_date = today()

    end = ledger.validate_date(
        to_date,
        "to date",
    )

    if from_date is None or from_date == "":

        from_date = str(
            add_months(end, -1)
        )

    statement = ledger.load_statement(
        customer,
        from_date,
        end,
    )

    return build_response(
        statement,
        filters,
        page,
        page_size,
        fingerprint,
    )


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_full_statement(customer, from_date=None, to_date=None, company=None, payment_view="consolidated"):
    """Return one verified snapshot for the scrollable Recovery Center ledger."""
    statement = ledger.load_statement(customer, from_date or None, to_date or today(), payment_view)
    return {
        "payment_view": payment_view,
        **{key: statement[key] for key in ("company", "customer", "currency", "from_date",
                                          "to_date", "summary", "records")},
        "statement_fingerprint": statement_fingerprint(statement),
    }
