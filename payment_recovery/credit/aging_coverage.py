import hashlib
import json

import frappe

from frappe.utils import getdate, today

from payment_recovery.credit.aging_verification import (
    authorize_verification,
)

from payment_recovery.customer360 import aging

# PR INDEPENDENT RUNTIME COVERAGE V1

from payment_recovery.credit.aging_independent import (
    verify_independent_coverage,
)


SUPPORTED_VOUCHERS = frozenset({
    "Sales Invoice",
    "Payment Entry",
    "Journal Entry",
})


def fingerprint(records):

    canonical = sorted(
        json.dumps(
            dict(row),
            sort_keys=True,
            default=str,
            ensure_ascii=False,
        )
        for row in records
    )

    return hashlib.sha256(
        json.dumps(
            canonical,
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()


def _source_identities(company, customer, report_date):

    rows = frappe.db.sql(
        """
        SELECT DISTINCT
            p.voucher_type,
            p.voucher_no,
            p.account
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

        UNION

        SELECT DISTINCT
            g.voucher_type,
            g.voucher_no,
            g.account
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
        (
            company, customer, report_date,
            company, customer, report_date,
        ),
        as_dict=True,
    )

    identities = set()

    for row in rows:

        identities.add((
            row.voucher_type,
            row.voucher_no,
        ))

        identities.add((
            "Account",
            row.account,
        ))

    return identities


def _source_readable(doctype, name, company):

    if doctype not in (
        SUPPORTED_VOUCHERS | {"Account"}
    ):

        return False

    if not name:

        return False

    if not frappe.has_permission(
        doctype, "read"
    ):

        return False

    if not frappe.db.exists(doctype, name):

        return False

    doc = frappe.get_doc(doctype, name)

    if doc.get("company") != company:

        return False

    if doctype != "Account":

        if doc.docstatus != 1:

            return False

    if not frappe.has_permission(
        doctype,
        "read",
        doc=doc,
    ):

        return False

    return True


def verify_source_permissions(customer):

    """
    Internal automation permission gate.

    Does not elevate user privileges.
    Does not expose hidden voucher identities.
    Does not modify accounting documents.
    """

    settings = authorize_verification(customer)

    company = settings.company

    report_date = getdate(today())

    sources = _source_identities(
        company,
        customer,
        report_date,
    )

    denied = 0

    for doctype, name in sources:

        if not _source_readable(
            doctype,
            name,
            company,
        ):

            denied += 1

    return {
        "company": company,
        "customer": customer,
        "report_date": str(report_date),
        "source_permissions_verified":
            denied == 0,
        "status": (
            "SOURCE_PERMISSIONS_VERIFIED"
            if denied == 0
            else "SOURCE_PERMISSION_REVIEW"
        ),
        "independent_coverage_verified": False,
        "resolution_allowed": False,
    }


def assess_voucher_coverage(customer):

    settings = authorize_verification(customer)

    data = aging.load_aging(
        customer,
        basis="Due Date",
        payment_terms=0,
    )

    if (
        data["company"] != settings.company
        or data["customer"] != customer
    ):

        frappe.throw(
            "Aging coverage scope mismatch."
        )

    permission_result = (
        verify_source_permissions(customer)
    )

    if (
        permission_result["report_date"]
        != data["report_date"]
    ):

        frappe.throw(
            "Aging coverage date mismatch."
        )

    records = data["records"]

    independent = {
        "status": "SOURCE_PERMISSION_REVIEW",
        "independent_coverage_verified": False,
    }

    if permission_result["source_permissions_verified"]:

        independent = verify_independent_coverage(
            customer,
            data,
        )

    verified = (
        independent["independent_coverage_verified"]
        is True
    )

    return {
        **permission_result,
        "independent_status": independent["status"],
        "independent_coverage_verified": verified,
        "resolution_allowed": verified,
        "currency": data["currency"],
        "summary": aging.summarize(records),
        "voucher_fingerprint": fingerprint(records),
        "visible_voucher_rows": len(records),
        "sales_blocking_enabled": False,
    }
