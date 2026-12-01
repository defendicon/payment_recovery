from collections import defaultdict
from math import isfinite

import frappe

from frappe.utils import flt, getdate, today

from payment_recovery.credit.aging_verification import (
    authorize_verification,
)

from payment_recovery.customer360 import aging


SUPPORTED_TYPES = frozenset({
    "Sales Invoice",
    "Payment Entry",
})

REQUIRED_FIELDS = {
    "Sales Invoice": {
        "company",
        "customer",
        "posting_date",
        "due_date",
        "grand_total",
        "base_grand_total",
        "outstanding_amount",
        "is_return",
        "return_against",
        "update_outstanding_for_self",
        "debit_to",
        "currency",
    },
    "Payment Entry": {
        "company",
        "party_type",
        "party",
        "posting_date",
        "paid_amount",
        "received_amount",
        "base_paid_amount",
        "base_received_amount",
        "unallocated_amount",
    },
    "Account": {
        "company",
        "account_type",
        "account_currency",
    },
    "Payment Ledger Entry": {
        "company",
        "account",
        "party",
        "party_type",
        "posting_date",
        "voucher_type",
        "voucher_no",
        "against_voucher_type",
        "against_voucher_no",
        "amount",
        "amount_in_account_currency",
        "account_currency",
        "delinked",
    },
}


def fields_readable(doctype):

    if doctype not in REQUIRED_FIELDS:

        return False

    if not frappe.has_permission(
        doctype, "read"
    ):

        return False

    permitted = set(
        frappe.get_meta(
            doctype
        ).get_permitted_fieldnames(
            user=frappe.session.user,
            permission_type="read",
        )
    )

    return REQUIRED_FIELDS[
        doctype
    ].issubset(permitted)


def result(status, verified=False):

    return {
        "status": status,
        "independent_coverage_verified":
            bool(verified),
        "raw_ledger_data_exposed": False,
    }


def money(value):

    if value is None or isinstance(value, bool):

        frappe.throw("Invalid ledger amount.")

    value = float(value)

    if not isfinite(value):

        frappe.throw("Non-finite ledger amount.")

    return value


def _load_entries(company, customer, report_date):

    return frappe.db.sql(
        """
        SELECT
            p.name,
            p.account,
            p.account_currency,
            p.voucher_type,
            p.voucher_no,
            p.against_voucher_type,
            p.against_voucher_no,
            p.posting_date,
            p.amount,
            p.amount_in_account_currency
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
        (company, customer, report_date),
        as_dict=True,
    )


def _compare_balances(expected, actual):

    if set(expected) != set(actual):

        return False

    return all(
        flt(expected[key] - actual[key], 2) == 0
        for key in expected
    )


def verify_independent_coverage(customer, data):

    """
    Restricted internal verification.

    Only current invoice-level, company-currency
    Sales Invoice and Payment Entry transactions
    are supported in this first release.

    No raw ledger values or hidden identities
    are returned to the caller.
    """

    settings = authorize_verification(customer)

    company = settings.company

    report_date = getdate(today())

    currency = frappe.db.get_value(
        "Company",
        company,
        "default_currency",
    )

    if (
        data["company"] != company
        or data["customer"] != customer
        or getdate(data["report_date"]) != report_date
        or data["currency"] != currency
        or data["aging_basis"] != "Due Date"
        or data["payment_terms"] != 0
    ):

        return result("SCOPE_REVIEW")

    for doctype in (
        "Payment Ledger Entry",
        "Account",
        "Sales Invoice",
        "Payment Entry",
    ):

        if not fields_readable(doctype):

            return result("FIELD_PERMISSION_REVIEW")

    entries = _load_entries(
        company,
        customer,
        report_date,
    )

    entry_names = {
        row.name for row in entries
    }

    # Compare raw scoped ledger identities with
    # permission-filtered ledger identities.

    if entry_names:

        visible_names = set(
            frappe.get_list(
                "Payment Ledger Entry",
                filters={
                    "name": [
                        "in",
                        sorted(entry_names),
                    ],
                    "company": company,
                    "party_type": "Customer",
                    "party": customer,
                    "delinked": 0,
                },
                pluck="name",
                limit_page_length=0,
            )
        )

        if visible_names != entry_names:

            return result(
                "LEDGER_PERMISSION_REVIEW"
            )

    documents = {}

    accounts = {}

    identities = set()

    for row in entries:

        if (
            row.voucher_type not in SUPPORTED_TYPES
            or row.against_voucher_type
                not in SUPPORTED_TYPES
        ):

            return result(
                "UNSUPPORTED_VOUCHER_REVIEW"
            )

        if row.account_currency != currency:

            return result("CURRENCY_REVIEW")

        if flt(
            money(row.amount)
            - money(row.amount_in_account_currency),
            2,
        ) != 0:

            return result("CURRENCY_REVIEW")

        if row.account not in accounts:

            account = frappe.get_doc(
                "Account",
                row.account,
            )

            if (
                account.company != company
                or account.account_type != "Receivable"
                or account.account_currency != currency
                or not frappe.has_permission(
                    "Account",
                    "read",
                    doc=account,
                )
            ):

                return result(
                    "ACCOUNT_PERMISSION_REVIEW"
                )

            accounts[row.account] = True

        key = (
            row.voucher_type,
            row.voucher_no,
        )

        if key not in documents:

            doc = frappe.get_doc(*key)

            if (
                doc.company != company
                or doc.docstatus != 1
                or getdate(doc.posting_date)
                    > report_date
                or not frappe.has_permission(
                    row.voucher_type,
                    "read",
                    doc=doc,
                )
            ):

                return result(
                    "SOURCE_DOCUMENT_REVIEW"
                )

            if row.voucher_type == "Sales Invoice":

                if doc.customer != customer:

                    return result(
                        "CUSTOMER_SCOPE_REVIEW"
                    )

                if doc.currency != currency:

                    return result(
                        "CURRENCY_REVIEW"
                    )

                # PR SALES RETURN SUPPORT V1
                # Return allocation is validated
                # after collecting all source documents.

                if doc.is_return:

                    if doc.get(
                        "update_outstanding_for_self"
                    ) not in (0, 1):

                        return result(
                            "RETURN_CONFIGURATION_REVIEW"
                        )

            elif (
                doc.party_type != "Customer"
                or doc.party != customer
            ):

                return result(
                    "CUSTOMER_SCOPE_REVIEW"
                )

            documents[key] = doc

        identities.add((
            row.account,
            row.voucher_type,
            row.voucher_no,
        ))

    return_map = {}

    for (doctype, name), doc in documents.items():

        if (
            doctype != "Sales Invoice"
            or not doc.is_return
        ):

            continue

        original_name = doc.get(
            "return_against"
        )

        independent = bool(
            doc.get(
                "update_outstanding_for_self"
            )
        )

        if original_name:

            if original_name == name:

                return result(
                    "RETURN_REFERENCE_REVIEW"
                )

            original = frappe.get_doc(
                "Sales Invoice",
                original_name,
            )

            if (
                original.docstatus != 1
                or original.company != company
                or original.customer != customer
                or original.is_return
                or original.currency != currency
                or original.debit_to != doc.debit_to
                or getdate(original.posting_date)
                    > getdate(doc.posting_date)
                or not frappe.has_permission(
                    "Sales Invoice",
                    "read",
                    doc=original,
                )
            ):

                return result(
                    "RETURN_REFERENCE_REVIEW"
                )

        if original_name and not independent:

            return_map[name] = original_name

        # Independent returns remain separate
        # credit vouchers.

    balances = defaultdict(float)

    for row in entries:

        against_no = row.against_voucher_no

        if (
            row.against_voucher_type
            == "Sales Invoice"
            and against_no in return_map
        ):

            against_no = return_map[against_no]

        target = (
            row.account,
            row.against_voucher_type,
            against_no,
        )

        # Do not guess allocation targets.

        if target not in identities:

            return result(
                "ALLOCATION_TARGET_REVIEW"
            )

        balances[target] += money(row.amount)

    expected = {
        key: flt(value, 2)
        for key, value in balances.items()
        if abs(flt(value, 2)) >= 0.01
    }

    actual = {}

    for row in data["records"]:

        key = (
            row["party_account"],
            row["voucher_type"],
            row["voucher_no"],
        )

        if key in actual:

            return result(
                "DUPLICATE_VOUCHER_REVIEW"
            )

        if key not in expected:

            return result(
                "UNEXPECTED_VOUCHER_REVIEW"
            )

        doc = documents.get((
            row["voucher_type"],
            row["voucher_no"],
        ))

        if doc is None:

            return result(
                "MISSING_SOURCE_REVIEW"
            )

        if getdate(
            row["posting_date"]
        ) != getdate(doc.posting_date):

            return result("POSTING_DATE_REVIEW")

        if row["voucher_type"] == "Sales Invoice":

            if not doc.due_date:

                return result("DUE_DATE_REVIEW")

            if (
                not row.get("due_date")
                or getdate(row["due_date"])
                    != getdate(doc.due_date)
            ):

                return result("DUE_DATE_REVIEW")

            aging_date = getdate(doc.due_date)

        else:

            if row.get("due_date"):

                return result("PAYMENT_DATE_REVIEW")

            aging_date = getdate(doc.posting_date)

        age = (report_date - aging_date).days

        expected_bucket = (
            "range0" if age < 0
            else "range1" if age <= 30
            else "range2" if age <= 60
            else "range3" if age <= 90
            else "range4" if age <= 120
            else "range5"
        )

        outstanding = flt(
            money(row["outstanding"]),
            2,
        )

        if row["age"] != age:

            return result("AGING_DATE_REVIEW")

        for bucket in aging.BUCKETS:

            expected_amount = (
                outstanding
                if bucket == expected_bucket
                else 0
            )

            if flt(
                money(row["buckets"][bucket])
                - expected_amount,
                2,
            ) != 0:

                return result(
                    "AGING_BUCKET_REVIEW"
                )

        actual[key] = outstanding

    if not _compare_balances(
        expected, actual
    ):

        return result("VOUCHER_BALANCE_REVIEW")

    return result(
        "INDEPENDENT_COVERAGE_VERIFIED",
        verified=True,
    )
