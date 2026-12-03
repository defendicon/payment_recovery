import frappe

from frappe.utils import getdate, today, now_datetime

from payment_recovery.commitments import (
    service,
    agreements,
    generation,
)


def prepare_revision(
    account,
    document,
    changes,
    settings,
    lock=False,
):

    if not settings.enable_agreement_schedule_revision:

        frappe.throw(
            "Agreement schedule revision is disabled."
        )

    if document.agreement_status not in (
        "Active",
        "Suspended",
    ):

        frappe.throw(
            "Agreement is not eligible for schedule revision."
        )

    if account.recovery_status != "Active":

        frappe.throw(
            "Recovery account is not active."
        )

    if frappe.db.exists(
        "Recovery Payment Instruction",
        {
            "recurring_agreement": document.name,
            "instruction_status": "Active",
        },
    ):

        frappe.throw(
            "Resolve active payment instructions before revision."
        )

    history = generation.reconcile(
        document,
        lock=lock,
    )

    original = history["snapshot"]["configuration"]

    allowed = {
        "installment_amount",
        "start_date",
        "end_date",
        "frequency",
        "interval",
        "working_days",
        "holidays",
    }

    if not changes or set(changes) - allowed:

        frappe.throw(
            "Invalid schedule revision fields."
        )

    if "start_date" not in changes:

        frappe.throw(
            "Select the revised schedule start date."
        )

    if not changes["start_date"]:

        frappe.throw(
            "Revised start date is required."
        )

    start = getdate(changes["start_date"])

    if start < getdate(today()):

        frappe.throw(
            "Revised schedule cannot be backdated."
        )

    if history["children"]:

        last_due = getdate(
            history["children"][-1].scheduled_due_date
        )

        if start <= last_due:

            frappe.throw(
                "Revised schedule must start after "
                "the last generated installment."
            )

    config = {
        key: original[key]
        for key in (
            "agreement_title",
            "agreement_model",
            "installment_amount",
            "start_date",
            "end_date",
            "frequency",
            "interval",
            "working_days",
            "holidays",
            "agreement_amount",
            "purpose_code",
            "purpose_invoice",
            "purpose_description",
            "remarks",
        )
    }

    config.update(changes)

    if document.agreement_model == "Fixed Outstanding":

        remaining = history["parent_reserved"]

        if remaining <= service.ZERO:

            frappe.throw(
                "No ungenerated principal remains."
            )

        config["agreement_amount"] = float(
            remaining
        )

    if (
        history["generated_count"]
        >= document.scheduled_installments
    ):

        frappe.throw(
            "All original installments have been generated."
        )

    replacement = agreements.build_configuration(
        account,
        settings,
        **config,
    )

    capacity = agreements.validate_capacity(
        account,
        settings,
        replacement,
        lock=lock,
        exclude=document.name,
    )

    return {
        "replacement": replacement,
        "capacity": capacity,
        "original_generated_count":
            history["generated_count"],
        "original_generated_unpaid":
            float(history["generated_unpaid"]),
        "released_parent_reservation":
            float(history["parent_reserved"]),
    }


def execute_revision(
    account,
    document,
    changes,
    settings,
    request,
):

    prepared = prepare_revision(
        account,
        document,
        changes,
        settings,
        lock=True,
    )

    replacement = prepared["replacement"]

    old_status = document.agreement_status

    # Close future generation on the original agreement.
    # Existing installment commitments remain intact.

    document.agreement_status = "Cancelled"

    document.status_reason = (
        "Future schedule replaced through lifecycle request "
        + request.name
    )

    agreements.save_authorized(document)

    successor = frappe.new_doc(
        agreements.DT
    )

    successor.update(
        agreements.document_fields(replacement)
    )

    successor.update({

        "assigned_user":
            document.assigned_user
            or account.assigned_user
            or frappe.session.user,

        "agreement_status": (
            "Suspended"
            if old_status == "Suspended"
            else "Active"
        ),

        "requested_by":
            request.requested_by,

        "requested_on":
            request.requested_on,

        "decision_by":
            frappe.session.user,

        "decision_on":
            now_datetime(),

        "decision_reason":
            request.review_reason
            or "Approved schedule revision.",

        "activated_by":
            frappe.session.user,

        "activated_on":
            now_datetime(),

        "status_reason": (
            "Replacement of agreement "
            + document.name
            + " through request "
            + request.name
        ),

    })

    agreements.save_authorized(successor)

    generation.reconcile(
        document,
        lock=True,
    )

    generation.reconcile(
        successor,
        lock=True,
    )

    return {

        "original_agreement": document.name,

        "original_status":
            document.agreement_status,

        "replacement_agreement":
            successor.name,

        "replacement_status":
            successor.agreement_status,

        "replacement_schedule_fingerprint":
            successor.schedule_fingerprint,

        "preserved_installments":
            prepared["original_generated_count"],

        "preserved_generated_unpaid":
            prepared["original_generated_unpaid"],

        "released_parent_reservation":
            prepared["released_parent_reservation"],

        "replacement_expected_total":
            successor.expected_total,

    }
