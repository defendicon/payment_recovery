import frappe

from payment_recovery.commitments import service


@frappe.whitelist(methods=["POST"])
def preview_commitment(
    recovery_account,
    commitment_title,
    purpose_code,
    promised_amount,
    promised_date,
    purpose_invoice=None,
    purpose_description=None,
    remarks=None,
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
def create_commitment(
    recovery_account,
    commitment_title,
    purpose_code,
    promised_amount,
    promised_date,
    purpose_invoice=None,
    purpose_description=None,
    remarks=None,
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
