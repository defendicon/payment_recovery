import hashlib

from contextvars import ContextVar

from payment_recovery.configuration.scope import company_endpoint
import frappe

from frappe.utils import now_datetime, getdate

from payment_recovery.commitments import (
    service,
    allocation,
    agreements,
)

from payment_recovery.recovery import get_settings


DT = "Recovery Payment Instruction"

AUTHORIZED = ContextVar(
    "authorized_payment_instruction",
    default=None,
)


def validate_feature(settings):

    allocation.validate_feature(settings)

    if not settings.enable_payment_instructions:

        frappe.throw("Payment instructions are disabled.")


def save_authorized(document):

    token = AUTHORIZED.set(document)

    try:

        if document.is_new():

            document.insert(ignore_permissions=True)

        else:

            document.save(ignore_permissions=True)

    finally:

        AUTHORIZED.reset(token)


def validate_document(document):

    if AUTHORIZED.get() is not document:

        frappe.throw(
            "Use the authorized payment instruction service.",
            frappe.PermissionError,
        )

    service.money(
        document.confirmed_amount,
        positive=True,
    )

    if document.is_new():

        if document.instruction_status != "Active":

            frappe.throw("Invalid initial instruction status.")

        return

    before = document.get_doc_before_save()

    if not before:

        frappe.throw("Original instruction is unavailable.")

    allowed = {
        "instruction_status",
        "revoked_by",
        "revoked_on",
        "revocation_reason",
    }

    for field in document.meta.fields:

        key = field.fieldname

        if key not in allowed:

            if document.get(key) != before.get(key):

                frappe.throw(
                    "Immutable payment instruction field: " + key
                )

    if (

        before.instruction_status != "Active"

        or document.instruction_status != "Revoked"

        or not document.revoked_by

        or not document.revoked_on

        or not document.revocation_reason

    ):

        frappe.throw("Invalid instruction revocation.")


def validate_target(
    account,
    payment,
    purpose_code,
    recurring_agreement=None,
    target_commitment=None,
    lock=False,
):

    if purpose_code not in service.PURPOSES:

        frappe.throw("Invalid confirmed payment purpose.")

    if recurring_agreement and target_commitment:

        frappe.throw(
            "Select either an agreement or a commitment."
        )

    if (

        purpose_code != "GENERAL_RECOVERY"

        and not recurring_agreement

        and not target_commitment

    ):

        frappe.throw(
            "Separate settlement requires an explicit target."
        )

    invoice = None
    invoice_purpose = purpose_code in service.INVOICE_PURPOSES

    if recurring_agreement:

        parent = frappe.get_doc(
            agreements.DT,
            recurring_agreement,
            for_update=lock,
        )

        if (

            parent.recovery_account != account.name

            or parent.company != account.company

            or parent.customer != account.customer

        ):

            frappe.throw(
                "Agreement scope mismatch.",
                frappe.PermissionError,
            )

        if (

            parent.purpose_code != purpose_code

            or bool(parent.purpose_invoice) != invoice_purpose
            or (invoice_purpose and parent.agreement_model != "Fixed Outstanding")

            or parent.agreement_status != "Active"

        ):

            frappe.throw("Agreement is not eligible.")

        agreements.verify_snapshot(parent)
        invoice = parent.purpose_invoice or None

        if getdate(payment.posting_date) < getdate(parent.start_date):

            frappe.throw(
                "Payment predates the agreement."
            )

    if target_commitment:

        document = allocation.get_commitment(
            target_commitment,
            account,
            lock=lock,
        )

        if (

            allocation.effective_purpose(document)
                != purpose_code

            or bool(document.purpose_invoice) != invoice_purpose

        ):

            frappe.throw("Commitment purpose mismatch.")

        invoice = document.purpose_invoice or None

    if invoice_purpose:
        if not invoice:
            frappe.throw("An invoice-specific instruction requires an explicit target.")

        invoice_doc = frappe.get_doc("Sales Invoice", invoice, for_update=lock)
        invoice_doc.check_permission("read")
        expected_opening = "Yes" if purpose_code == "OPENING_BALANCE" else "No"
        if invoice_doc.is_opening != expected_opening:
            frappe.throw("Invoice opening status does not match the confirmed purpose.")

    return invoice


def confirmed_limit(capacity, invoice=None):
    """An invoice instruction cannot reserve more than its accounting reference."""
    if not invoice:
        return capacity["total"]

    reference = capacity["invoices"].get(invoice, service.ZERO)
    if reference <= service.ZERO:
        frappe.throw("Payment Entry has no matching invoice reference.")
    return min(capacity["total"], reference)


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def confirm_payment(
    payment_entry,
    purpose_code,
    confirmed_amount,
    reason,
    recurring_agreement=None,
    target_commitment=None,
    company=None,
):

    settings = get_settings()

    validate_feature(settings)

    reason = service.text(
        reason,
        "payment purpose evidence",
        maximum=1000,
    )

    amount = service.money(
        confirmed_amount,
        positive=True,
    )

    account, payment = allocation.get_payment_context(
        payment_entry,
        settings,
        lock=True,
    )

    capacity = allocation.payment_capacity(
        payment,
        settings,
    )

    invoice = validate_target(
        account,
        payment,
        purpose_code,
        recurring_agreement,
        target_commitment,
        lock=True,
    )

    if frappe.db.sql(
        "SELECT name FROM `tabRecovery Payment Instruction` "
        "WHERE payment_entry = %s FOR UPDATE",
        (payment.name,),
    ):

        frappe.throw(
            "Payment already has an instruction."
        )

    if allocation.active_allocations(
        payment_entry=payment.name,
        lock=True,
    ):

        frappe.throw(
            "Existing allocations require manual review "
            "before creating an instruction."
        )

    if amount > confirmed_limit(capacity, invoice):

        frappe.throw(
            "Confirmed amount exceeds eligible payment."
        )

    document = frappe.get_doc({

        "doctype": DT,

        "payment_entry": payment.name,

        "recovery_account": account.name,

        "company": account.company,

        "customer": account.customer,

        "purpose_code": purpose_code,

        "recurring_agreement": recurring_agreement,

        "target_commitment": target_commitment,

        "confirmed_amount": float(amount),

        "confirmation_reason": reason,

        "confirmed_by": frappe.session.user,

        "confirmed_on": now_datetime(),

        "instruction_status": "Active",

    })

    save_authorized(document)

    return {

        "status": "CONFIRMED",

        "instruction": document.name,

        "confirmed_amount": float(amount),

    }


def process_instruction(name):

    settings = get_settings()

    validate_feature(settings)

    initial = frappe.get_doc(DT, name)

    account, payment = allocation.get_payment_context(
        initial.payment_entry,
        settings,
        lock=True,
    )

    document = frappe.get_doc(
        DT,
        name,
        for_update=True,
    )

    if (

        document.payment_entry != payment.name

        or document.recovery_account != account.name

        or document.company != account.company

        or document.customer != account.customer

    ):

        frappe.throw("Payment instruction scope mismatch.")

    if document.instruction_status != "Active":

        return {
            "status": "INACTIVE",
            "created": [],
        }

    if payment.docstatus != 1:

        return allocation.reconcile_payment(
            payment.name
        )

    capacity = allocation.payment_capacity(
        payment,
        settings,
    )

    confirmed = service.money(
        document.confirmed_amount,
        positive=True,
    )

    if confirmed > capacity["total"]:

        frappe.throw(
            "Confirmed payment amount requires review."
        )

    history = frappe.db.sql(

        """
        SELECT name, allocation_status
        FROM `tabRecovery Payment Allocation`
        WHERE payment_entry = %s
        FOR UPDATE
        """,

        (payment.name,),

        as_dict=True,

    )

    if any(
        row.allocation_status == "Reversed"
        for row in history
    ):

        return {

            "status": "REVIEW_REQUIRED",

            "reason":
                "Payment has reversal history.",

            "created": [],

        }

    invoice = validate_target(

        account,

        payment,

        document.purpose_code,

        document.recurring_agreement,

        document.target_commitment,

        lock=True,

    )

    if confirmed > confirmed_limit(capacity, invoice):
        frappe.throw("Confirmed invoice amount requires reconciliation.")

    existing = allocation.active_allocations(
        payment_entry=payment.name,
        lock=True,
    )

    used = service.ZERO

    for row in existing:

        target = allocation.get_commitment(
            row.commitment,
            account,
            lock=True,
        )

        if (

            row.company != account.company

            or row.customer != account.customer

            or allocation.effective_purpose(target)
                != document.purpose_code

            or (row.reference_invoice or None) != invoice
            or (target.purpose_invoice or None) != invoice

            or (

                document.recurring_agreement

                and target.recurring_agreement
                    != document.recurring_agreement

            )

            or (

                document.target_commitment

                and target.name
                    != document.target_commitment

            )

        ):

            return {

                "status": "REVIEW_REQUIRED",

                "reason":
                    "Existing allocations conflict with confirmed purpose.",

                "created": [],

            }

        used += service.money(
            row.allocated_amount,
            positive=True,
        )

    remaining = confirmed - used

    if remaining < service.ZERO:

        frappe.throw(
            "Existing allocations exceed confirmed instruction."
        )

    if remaining == service.ZERO:

        return {

            "status": "COMPLETED",

            "created": [],

            "remaining_instruction": 0,

        }

    prepared = allocation.prepare_confirmed_purpose(

        payment.name,

        document.purpose_code,

        document.confirmation_reason,

        document.recurring_agreement,

        document.target_commitment,

        lock=True,

    )

    plan = []

    available = remaining

    for row in prepared["allocations"]:

        if available <= service.ZERO:

            break

        amount = min(
            available,
            service.money(row["amount"]),
        )

        if amount > service.ZERO:

            plan.append({

                "commitment": row["commitment"],

                "amount": float(amount),

            })

            available -= amount

    if not plan:

        return {

            "status": "WAITING_FOR_ELIGIBLE_COMMITMENTS",

            "created": [],

            "remaining_instruction": float(remaining),

        }

    request_id = hashlib.sha256(

        agreements.canonical({

            "instruction": document.name,

            "used": str(used),

            "plan": plan,

        }).encode("utf-8")

    ).hexdigest()

    token = allocation.INSTRUCTION_CONTEXT.set(
        document.name
    )

    try:

        result = allocation.apply(
            payment.name,
            plan,
            document.confirmation_reason,
            request_id,
            source="Manual",
        )

    finally:

        allocation.INSTRUCTION_CONTEXT.reset(token)

    result["instruction"] = document.name

    result["remaining_instruction"] = float(available)

    return result


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def apply_instruction(instruction, company=None):

    return process_instruction(instruction)


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def revoke_instruction(instruction, reason, company=None):

    settings = get_settings()

    validate_feature(settings)

    reason = service.text(
        reason,
        "revocation reason",
        maximum=1000,
    )

    initial = frappe.get_doc(DT, instruction)

    account, payment = allocation.get_payment_context(
        initial.payment_entry,
        settings,
        lock=True,
    )

    document = frappe.get_doc(
        DT,
        instruction,
        for_update=True,
    )

    if (

        document.recovery_account != account.name

        or document.payment_entry != payment.name

        or document.company != account.company

        or document.customer != account.customer

    ):

        frappe.throw(
            "Instruction scope mismatch.",
            frappe.PermissionError,
        )

    if document.instruction_status != "Active":

        frappe.throw("Instruction already revoked.")

    document.instruction_status = "Revoked"

    document.revoked_by = frappe.session.user

    document.revoked_on = now_datetime()

    document.revocation_reason = reason

    save_authorized(document)

    return {

        "status": "REVOKED",

        "instruction": document.name,

        "existing_allocations_preserved": True,

    }
