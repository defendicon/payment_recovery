from decimal import Decimal

import frappe

from frappe.utils import getdate

from erpnext.accounts.report.general_ledger import (
    general_ledger,
)

from payment_recovery.customer360 import ledger


TOLERANCE = Decimal("0.01")


def amount(value):

    return ledger.decimal_amount(value)


def close_enough(left, right):

    return abs(
        amount(left) - amount(right)
    ) <= TOLERANCE


def native_filters(statement, accounts):

    return frappe._dict({
        "company": statement["company"],
        "from_date": statement["from_date"],
        "to_date": statement["to_date"],
        "party_type": "Customer",
        "party": [statement["customer"]],
        "account": accounts,
        "categorize_by": (
            "Categorize by Voucher"
        ),
        "presentation_currency": (
            statement["currency"]
        ),
        "include_default_book_entries": 1,
        "finance_book": (
            statement["finance_book"]
        ),
        "show_opening_entries": 1,
        "disable_opening_balance_calculation": 0,
        "show_cancelled_entries": 0,
        "show_net_values_in_party_account": 0,
        "include_dimensions": 0,
        "show_remarks": 0,
        "ignore_err": 0,
        "ignore_cr_dr_notes": 0,
        "add_values_in_transaction_currency": 0,
    })


def parse_native_rows(rows, statement):

    labels = (
        general_ledger
        .get_translated_labels_for_totals()
    )

    if len(rows) < 3:

        frappe.throw(
            "Unexpected native GL report structure."
        )

    opening = rows[0]

    total = rows[-2]

    closing = rows[-1]

    if (
        opening.get("account")
            != labels["opening"]
        or total.get("account")
            != labels["total"]
        or closing.get("account")
            != labels["closing"]
    ):

        frappe.throw(
            "Native GL total rows could not be verified."
        )

    start = getdate(
        statement["from_date"]
    )

    end = getdate(
        statement["to_date"]
    )

    entries = []

    future_rows = []

    seen = set()

    for row in rows:

        if not row.get("posting_date"):

            if row.get("gl_entry"):

                frappe.throw(
                    "Invalid native GL transaction."
                )

            continue

        identity = row.get("gl_entry")

        if not identity or identity in seen:

            frappe.throw(
                "Duplicate or missing native GL identity."
            )

        seen.add(identity)

        if row.get("party") != statement["customer"]:

            frappe.throw(
                "Native GL customer scope mismatch."
            )

        posting = getdate(
            row["posting_date"]
        )

        if posting > end:

            future_rows.append(row)

            continue

        if posting < start:

            frappe.throw(
                "Unexpected historical transaction row."
            )

        entries.append(row)

    return {
        "opening_balance": float(
            amount(opening["debit"])
            - amount(opening["credit"])
        ),
        "total_debit": float(
            amount(total["debit"])
        ),
        "total_credit": float(
            amount(total["credit"])
        ),
        "closing_balance": float(
            amount(closing["debit"])
            - amount(closing["credit"])
        ),
        "records": entries,
        "future_rows": future_rows,
    }


def compare_transaction_rows(
    custom_rows,
    native_rows,
):

    custom = {
        row["gl_entry"]: row
        for row in custom_rows
    }

    native = {
        row["gl_entry"]: row
        for row in native_rows
    }

    mismatches = 0

    shared = set(custom) & set(native)

    for identity in shared:

        left = custom[identity]

        right = native[identity]

        same = (
            getdate(left["posting_date"])
            == getdate(right["posting_date"])
            and left["account"]
            == right["account"]
            and left["voucher_type"]
            == right["voucher_type"]
            and left["voucher_no"]
            == right["voucher_no"]
            and left["is_opening"]
            == right["is_opening"]
            and close_enough(
                left["debit"],
                right["debit"],
            )
            and close_enough(
                left["credit"],
                right["credit"],
            )
        )

        if not same:

            mismatches += 1

    return {
        "custom_rows": len(custom),
        "native_rows": len(native),
        "missing_native_rows": len(
            set(custom) - set(native)
        ),
        "unexpected_native_rows": len(
            set(native) - set(custom)
        ),
        "transaction_mismatches": mismatches,
        "rows_reconciled": (
            set(custom) == set(native)
            and mismatches == 0
        ),
    }


# PR GL HISTORICAL DATE RECONCILIATION V1

def verify_future_opening_rows(
    statement,
    native_rows,
    accounts,
):

    end = getdate(statement["to_date"])

    company = statement["company"]

    customer = statement["customer"]

    account_names = {
        row.name for row in accounts
    }

    debit = Decimal("0")

    credit = Decimal("0")

    seen = set()

    voucher_cache = {}

    for row in native_rows:

        identity = row.get("gl_entry")

        if not identity or identity in seen:

            frappe.throw(
                "Invalid future opening identity."
            )

        seen.add(identity)

        doc = frappe.get_doc(
            "GL Entry",
            identity,
        )

        if (
            doc.company != company
            or doc.party_type != "Customer"
            or doc.party != customer
            or doc.account not in account_names
            or doc.is_cancelled
            or doc.is_opening != "Yes"
            or getdate(doc.posting_date) <= end
            or doc.account_currency
                != statement["currency"]
            or (doc.finance_book or "") not in (
                "",
                statement["finance_book"],
            )
        ):

            frappe.throw(
                "Future opening entry scope mismatch."
            )

        if not frappe.has_permission(
            "GL Entry", "read", doc=doc
        ):

            frappe.throw(
                "Future opening entry access denied.",
                frappe.PermissionError,
            )

        ledger.check_voucher_access(
            doc.as_dict(),
            company,
            customer,
            voucher_cache,
        )

        if (
            getdate(row["posting_date"])
                != getdate(doc.posting_date)
            or row["account"] != doc.account
            or row["party"] != doc.party
            or row["voucher_type"] != doc.voucher_type
            or row["voucher_no"] != doc.voucher_no
            or row["is_opening"] != "Yes"
            or not close_enough(
                row["debit"], doc.debit
            )
            or not close_enough(
                row["credit"], doc.credit
            )
        ):

            frappe.throw(
                "Future opening source mismatch."
            )

        debit += amount(doc.debit)

        credit += amount(doc.credit)

    return {
        "verified_rows": len(seen),
        "debit": float(debit),
        "credit": float(credit),
        "net": float(debit - credit),
    }


def reconcile_statement(
    customer,
    from_date,
    to_date,
):

    # Native report execution is restricted to
    # Administrator during this diagnostic phase.

    if frappe.session.user != "Administrator":

        frappe.throw(
            "Ledger reconciliation requires Administrator.",
            frappe.PermissionError,
        )

    statement = ledger.load_statement(
        customer,
        from_date,
        to_date,
    )

    accounts = ledger.get_receivable_accounts(
        statement["company"]
    )

    filters = native_filters(
        statement,
        sorted(
            row.name
            for row in accounts
        ),
    )

    columns, rows = general_ledger.execute(
        filters
    )

    native = parse_native_rows(
        rows,
        statement,
    )

    summary = statement["summary"]

    differences = {}

    for key in [
        "opening_balance",
        "total_debit",
        "total_credit",
        "closing_balance",
    ]:

        differences[key] = float(
            amount(summary[key])
            - amount(native[key])
        )

    amounts_reconciled = all(
        abs(amount(value)) <= TOLERANCE
        for value in differences.values()
    )

    coverage = compare_transaction_rows(
        statement["records"],
        native["records"],
    )

    future_count = len(
        native["future_rows"]
    )

    adjustment = verify_future_opening_rows(
        statement,
        native["future_rows"],
        accounts,
    )

    adjusted_native = {
        "opening_balance":
            native["opening_balance"],

        "total_debit": float(
            amount(native["total_debit"])
            - amount(adjustment["debit"])
        ),

        "total_credit": float(
            amount(native["total_credit"])
            - amount(adjustment["credit"])
        ),

        "closing_balance": float(
            amount(native["closing_balance"])
            - amount(adjustment["net"])
        ),
    }

    adjusted_differences = {
        key: float(
            amount(summary[key])
            - amount(adjusted_native[key])
        )
        for key in differences
    }

    adjusted_amounts_reconciled = all(
        abs(amount(value)) <= TOLERANCE
        for value in adjusted_differences.values()
    )

    native_identity_valid = close_enough(
        native["closing_balance"],
        amount(native["opening_balance"])
        + amount(native["total_debit"])
        - amount(native["total_credit"]),
    )

    adjusted_identity_valid = close_enough(
        adjusted_native["closing_balance"],
        amount(adjusted_native["opening_balance"])
        + amount(adjusted_native["total_debit"])
        - amount(adjusted_native["total_credit"]),
    )

    reconciled = (
        adjusted_amounts_reconciled
        and coverage["rows_reconciled"]
        and native_identity_valid
        and adjusted_identity_valid
        and adjustment["verified_rows"] == future_count
    )

    status = (
        "RECONCILED_WITH_DATE_ADJUSTMENT"
        if reconciled and future_count
        else "RECONCILED"
        if reconciled
        else "REVIEW_REQUIRED"
    )

    return {
        "company": statement["company"],
        "customer": customer,
        "currency": statement["currency"],
        "from_date": statement["from_date"],
        "to_date": statement["to_date"],
        "custom_summary": summary,
        "native_summary": {
            key: native[key]
            for key in differences
        },
        "differences": differences,
        "adjusted_native_summary": adjusted_native,
        "adjusted_differences": adjusted_differences,
        "future_opening_adjustment": adjustment,
        "adjusted_amounts_reconciled":
            adjusted_amounts_reconciled,
        "native_identity_valid":
            native_identity_valid,
        "adjusted_identity_valid":
            adjusted_identity_valid,
        "future_native_opening_rows": future_count,
        "amounts_reconciled": amounts_reconciled,
        **coverage,
        "reconciled": reconciled,
        "status": status,
        "accounting_writes": 0,
    }
