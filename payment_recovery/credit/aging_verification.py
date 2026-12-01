import frappe

from frappe.utils import flt, getdate, today

from payment_recovery.security.policies import require

from payment_recovery.credit.exposure import (
    check_credit_access,
)

from payment_recovery.credit.alerts import (
    get_management_recipient,
)

from payment_recovery.credit.profile import (
    classify_customer,
)

from payment_recovery.customer360 import aging


TOLERANCE = 0.01


def authorize_verification(customer):

    settings = check_credit_access()

    require("manage_automation")

    user = frappe.session.user

    if user != "Administrator":

        recipient = get_management_recipient(
            settings
        )

        if user != recipient:

            frappe.throw(
                "Aging verification access denied.",
                frappe.PermissionError,
            )

    authorized = aging.authorize(customer)

    if authorized.company != settings.company:

        frappe.throw(
            "Aging verification company mismatch.",
            frappe.PermissionError,
        )

    classification = classify_customer(
        customer,
        settings,
    )

    if (
        classification["classification"]
        != "Commercial"
        or classification["disabled"]
    ):

        frappe.throw(
            "Customer is not eligible for aging verification.",
            frappe.PermissionError,
        )

    return settings


def _ledger_totals(company, customer, report_date):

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
        (company, customer, report_date),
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
        (company, customer, report_date),
    )[0][0]

    return flt(ple, 2), flt(gl, 2)


def verify_customer_aging(customer):

    """
    Internal administrative verification.

    No public RPC access.

    Never changes the session user.

    Never returns raw accounting ledger totals.

    A matched net balance alone does not prove
    complete voucher visibility for restricted users.
    """

    settings = authorize_verification(customer)

    report_date = getdate(today())

    data = aging.get_aging_summary(
        customer,
        report_date=report_date,
        basis="Due Date",
        payment_terms=0,
    )

    if (
        data["company"] != settings.company
        or data["customer"] != customer
        or getdate(data["report_date"]) != report_date
    ):

        frappe.throw(
            "Aging verification scope mismatch."
        )

    summary = data["summary"]

    ple, gl = _ledger_totals(
        settings.company,
        customer,
        report_date,
    )

    native = flt(
        summary["net_receivable"], 2
    )

    ledger_consistent = (
        abs(flt(native - ple, 2)) <= TOLERANCE
        and abs(flt(ple - gl, 2)) <= TOLERANCE
        and summary["buckets_reconciled"]
    )

    # Conservative initial policy.
    # Restricted-user voucher completeness needs
    # separate independent verification.

    coverage_verified = (
        frappe.session.user == "Administrator"
    )

    status = (
        "VERIFIED"
        if ledger_consistent and coverage_verified
        else "NET_MATCH_ONLY"
        if ledger_consistent
        else "REVIEW_REQUIRED"
    )

    return {
        "company": settings.company,
        "customer": customer,
        "currency": data["currency"],
        "report_date": str(report_date),
        "summary": summary,
        "verification": {
            "status": status,
            "ledger_consistent":
                bool(ledger_consistent),
            "coverage_verified":
                bool(coverage_verified),
            "resolution_allowed": bool(
                ledger_consistent
                and coverage_verified
            ),
            "raw_ledger_totals_exposed": False,
        },
        "sales_blocking_enabled": False,
    }
