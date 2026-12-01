import frappe

from payment_recovery.credit import (
    aging_risk,
    aging_coverage,
    aging_verification,
)

# PR INDEPENDENT RUNTIME COVERAGE V1

from payment_recovery.credit.aging_verification import (
    authorize_verification,
    _ledger_totals,
)

from frappe.utils import flt, getdate


def assess_customer(customer):

    """
    Internal unified aging assessment.

    No accounting writes.
    No session privilege elevation.
    No public RPC exposure.

    Restricted-user automatic resolution remains
    disabled until independent runtime completeness
    verification is available.
    """

    settings = authorize_verification(customer)

    config = aging_risk.get_config(settings)

    accounting = (
        aging_verification.verify_customer_aging(
            customer
        )
    )

    coverage = (
        aging_coverage.assess_voucher_coverage(
            customer
        )
    )

    for field in (
        "company",
        "customer",
        "currency",
        "report_date",
    ):

        if accounting.get(field) != coverage.get(field):

            frappe.throw(
                "Aging assessment scope inconsistency: "
                + field
            )

    if (
        accounting["company"] != settings.company
        or accounting["customer"] != customer
    ):

        frappe.throw(
            "Aging assessment customer scope mismatch."
        )

    verification = accounting["verification"]

    summary_matches = (
        accounting["summary"] == coverage["summary"]
    )

    # Verify the independently assessed dataset
    # against current scoped accounting totals.

    ple, gl = _ledger_totals(
        settings.company,
        customer,
        getdate(coverage["report_date"]),
    )

    native = flt(
        coverage["summary"]["net_receivable"],
        2,
    )

    ledger_consistent = (
        verification["ledger_consistent"] is True
        and abs(flt(native - ple, 2)) <= 0.01
        and abs(flt(ple - gl, 2)) <= 0.01
        and coverage["summary"]["buckets_reconciled"]
    )

    permissions_verified = (
        coverage["source_permissions_verified"] is True
    )

    independent_coverage = (
        coverage["independent_coverage_verified"] is True
    )

    result = {
        "company": settings.company,
        "customer": customer,
        "currency": accounting["currency"],
        "report_date": accounting["report_date"],
        "summary": accounting["summary"],
        "summary_consistent": summary_matches,
        "ledger_consistent": ledger_consistent,
        "source_permissions_verified":
            permissions_verified,
        "independent_coverage_verified":
            independent_coverage,
        "independent_status":
            coverage.get("independent_status"),
        "voucher_fingerprint":
            coverage["voucher_fingerprint"],
        "visible_voucher_rows":
            coverage["visible_voucher_rows"],
        "assessment_status": "REVIEW_REQUIRED",
        "detection_allowed": False,
        "resolution_allowed": False,
        "aging_enabled": config["enabled"],
        "risks": [],
        "sales_blocking_enabled": False,
    }

    if not permissions_verified:

        result["assessment_status"] = (
            "SOURCE_PERMISSION_REVIEW"
        )

        return result

    if not summary_matches:

        result["assessment_status"] = (
            "ASSESSMENT_INCONSISTENT"
        )

        return result

    if not ledger_consistent:

        result["assessment_status"] = (
            "ACCOUNTING_MISMATCH"
        )

        if config["detect_mismatch"]:

            result["risks"] = [{
                "code":
                    "AGING_RECONCILIATION_MISMATCH",
                "severity": "High",
                "message": (
                    "Accounting consistency check "
                    "requires management review."
                ),
                "amount": None,
            }]

        # Preserve existing recovery risks.
        # Do not treat a ledger mismatch as settlement.

        return result

    result["risks"] = (
        aging_risk.evaluate_aging_risks(
            accounting["summary"],
            config,
            reconciliation={
                "reconciled": True
            },
        )
    )

    result["detection_allowed"] = True

    if independent_coverage:

        result["assessment_status"] = "VERIFIED"

        # Independent voucher verification now
        # supplies the previously missing evidence.
        # Earlier permission and ledger gates
        # must also have passed.

        result["resolution_allowed"] = (
            permissions_verified
            and summary_matches
            and ledger_consistent
            and coverage["resolution_allowed"] is True
        )

    else:

        result["assessment_status"] = (
            "CONSISTENT_SOURCE_PERMISSIONS"
        )

    return result
