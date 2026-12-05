from payment_recovery.configuration.scope import company_endpoint
import frappe

from payment_recovery.commitments import service


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def preview_commitment(
    recovery_account,
    commitment_title,
    purpose_code,
    promised_amount,
    promised_date,
    purpose_invoice=None,
    purpose_description=None,
    remarks=None,
    company=None,
):

    request = service.validate_request(
        commitment_title,
        purpose_code,
        promised_amount,
        promised_date,
        purpose_invoice,
        purpose_description,
        remarks,
    )

    return service.preview_commitment(
        recovery_account, request
    )


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def create_commitment(
    recovery_account,
    commitment_title,
    purpose_code,
    promised_amount,
    promised_date,
    purpose_invoice=None,
    purpose_description=None,
    remarks=None,
    company=None,
):

    request = service.validate_request(
        commitment_title,
        purpose_code,
        promised_amount,
        promised_date,
        purpose_invoice,
        purpose_description,
        remarks,
    )

    return service.create_commitment(
        recovery_account, request
    )
