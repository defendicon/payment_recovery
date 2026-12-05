import hashlib
import json

from collections import defaultdict
from contextvars import ContextVar

from payment_recovery.configuration.scope import company_endpoint
import frappe

from frappe.utils import (
    today,
    getdate,
    now_datetime,
)

from payment_recovery.commitments import service

from payment_recovery.recovery import get_settings

from payment_recovery.security.policies import require_account


DT = "Recovery Payment Allocation"

COMMITMENT = "Customer Payment Commitment"

AUTHORIZED_ALLOCATION = ContextVar(
    "authorized_recovery_allocation",
    default=None,
)

MATCHABLE = tuple(service.ACTIVE_STATUSES) + (
    "Completed",
)


INSTRUCTION_CONTEXT = ContextVar(
    "recovery_allocation_instruction",
    default=None,
)


def validate_instruction_access(
    payment,
    plan,
    requested,
    payment_used,
    lock=False,
):

    if not frappe.db.exists(
        "DocType", "Recovery Payment Instruction"
    ):
        return

    query = """
        SELECT *
        FROM `tabRecovery Payment Instruction`
        WHERE payment_entry = %s
        AND instruction_status = 'Active'
    """

    if lock:
        query += " FOR UPDATE"

    rows = frappe.db.sql(
        query,
        (payment.name,),
        as_dict=True,
    )

    if not rows:
        return

    if len(rows) != 1:
        frappe.throw("Payment instruction requires review.")

    instruction = rows[0]

    if INSTRUCTION_CONTEXT.get() != instruction.name:
        frappe.throw(
            "Payment is controlled by an active recovery instruction."
        )

    if (
        instruction.company != payment.company
        or instruction.customer != payment.party
    ):
        frappe.throw("Instruction payment scope mismatch.")

    if (
        payment_used + requested
        > service.money(instruction.confirmed_amount)
    ):
        frappe.throw("Allocation exceeds confirmed instruction.")

    for row in plan:

        document = row["document"]

        if (
            document.recovery_account
                != instruction.recovery_account
            or row["purpose"] != instruction.purpose_code
            or bool(row["invoice"]) != (instruction.purpose_code in service.INVOICE_PURPOSES)
            or (row["invoice"] or None) != (document.purpose_invoice or None)
            or (
                instruction.purpose_code in service.INVOICE_PURPOSES
                and not (instruction.recurring_agreement or instruction.target_commitment)
            )
            or (
                instruction.recurring_agreement
                and document.recurring_agreement
                    != instruction.recurring_agreement
            )
            or (
                instruction.target_commitment
                and document.name
                    != instruction.target_commitment
            )
        ):
            frappe.throw("Allocation conflicts with payment instruction.")


def validate_previous_payment_history(
    document,
    settings,
    lock=False,
):

    rows = active_allocations(
        commitment=document.name,
        lock=lock,
    )

    for name in sorted({
        row.payment_entry for row in rows
    }):

        account, payment = get_payment_context(
            name,
            settings,
            lock=lock,
        )

        capacity = payment_capacity(payment, settings)

        existing = active_allocations(
            payment_entry=name,
            lock=lock,
        )

        total = service.ZERO

        invoice_totals = defaultdict(
            lambda: service.ZERO
        )

        for row in existing:

            if (
                row.company != account.company
                or row.customer != account.customer
            ):
                frappe.throw("Previous allocation scope mismatch.")

            amount = service.money(
                row.allocated_amount,
                positive=True,
            )

            total += amount

            if row.reference_invoice:
                invoice_totals[row.reference_invoice] += amount

        if total > capacity["total"]:
            frappe.throw("Previous payment requires reconciliation.")

        for invoice, amount in invoice_totals.items():

            if amount > capacity["invoices"].get(
                invoice, service.ZERO
            ):
                frappe.throw(
                    "Previous invoice allocation requires reconciliation."
                )


def validate_feature(settings):

    service.validate_feature_access(settings)

    if not settings.enable_purpose_matching:

        frappe.throw(
            "Purpose-aware payment allocation is disabled."
        )


def authorize_account(name, settings, lock=False):

    actor = frappe.session.user

    if (

        not actor

        or actor == "Guest"

        or not frappe.db.get_value(
            "User", actor, "enabled"
        )

    ):

        frappe.throw(
            "Access denied.",
            frappe.PermissionError,
        )

    account = frappe.get_doc(

        service.ACCOUNT,

        name,

        for_update=lock,

    )

    require_account(account, "approve_credit")

    account.check_permission("read")

    frappe.get_doc(

        "Customer",

        account.customer,

    ).check_permission("read")

    if account.company != settings.company:

        frappe.throw(
            "Recovery company mismatch.",
            frappe.PermissionError,
        )

    return account


def get_payment_context(name, settings, lock=False):

    name = service.text(name, "Payment Entry")

    payment = frappe.get_doc(
        "Payment Entry",
        name,
    )

    payment.check_permission("read")

    accounts = frappe.get_all(

        service.ACCOUNT,

        filters={

            "company": payment.company,

            "customer": payment.party,

        },

        pluck="name",

    )

    if len(accounts) != 1:

        frappe.throw(
            "Payment requires a unique recovery account."
        )

    account = authorize_account(

        accounts[0],

        settings,

        lock=lock,

    )

    if lock:

        payment = frappe.get_doc(

            "Payment Entry",

            name,

            for_update=True,

        )

        payment.check_permission("read")

    if (

        payment.company != account.company

        or payment.party != account.customer

        or payment.party_type != "Customer"

        or payment.payment_type != "Receive"

        or payment.paid_from != settings.receivable_account

    ):

        frappe.throw(

            "Payment and recovery account scope mismatch.",

            frappe.PermissionError,

        )

    return account, payment


def payment_capacity(payment, settings):

    if (

        payment.docstatus != 1

        or payment.is_opening != "No"

        or getdate(payment.posting_date) > getdate(today())

    ):

        frappe.throw(
            "Payment is not eligible for allocation."
        )

    currency = frappe.db.get_value(

        "Company",

        payment.company,

        "default_currency",

    )

    if (

        payment.paid_from_account_currency != currency

        or payment.paid_to_account_currency != currency

        or frappe.db.get_value(

            "Account",

            settings.receivable_account,

            "account_currency",

        ) != currency

    ):

        frappe.throw(
            "Foreign currency payment requires review."
        )

    if (

        payment.get("deductions")

        or service.money(
            abs(payment.difference_amount or 0)
        ) != service.ZERO

    ):

        frappe.throw(
            "Payment deductions or differences require review."
        )

    amounts = [

        service.money(
            payment.get(field),
            positive=True,
        )

        for field in (

            "paid_amount",

            "received_amount",

            "base_paid_amount",

            "base_received_amount",

        )

    ]

    if len(set(amounts)) != 1:

        frappe.throw(
            "Payment amount reconciliation requires review."
        )

    total = amounts[0]

    invoices = defaultdict(
        lambda: service.ZERO
    )

    reference_total = service.ZERO

    unsupported_references = []

    for reference in payment.references:

        amount = service.money(
            reference.allocated_amount
        )

        reference_total += amount

        if reference.reference_doctype != "Sales Invoice":

            unsupported_references.append(

                reference.reference_doctype

            )

            continue

        invoice = frappe.get_doc(

            "Sales Invoice",

            reference.reference_name,

        )

        invoice.check_permission("read")

        if (

            invoice.company != payment.company

            or invoice.customer != payment.party

            or invoice.currency != currency

            or invoice.debit_to != settings.receivable_account

            or invoice.docstatus != 1

            or invoice.is_return

        ):

            frappe.throw(
                "Payment invoice reference requires review."
            )

        invoices[invoice.name] += amount

    if reference_total != service.money(

        payment.total_allocated_amount or 0

    ):

        frappe.throw(
            "Payment reference amount mismatch."
        )

    if (

        reference_total

        + service.money(payment.unallocated_amount or 0)

        != total

    ):

        frappe.throw(
            "Payment amount is not fully reconciled."
        )

    if unsupported_references:

        frappe.throw(

            "Payment has non-invoice accounting references "
            "requiring manual accounting review."

        )

    return {

        "total": total,

        "currency": currency,

        "invoices": dict(invoices),

        "unallocated": service.money(

            payment.unallocated_amount or 0

        ),

    }


def active_allocations(
    payment_entry=None,
    commitment=None,
    lock=False,
):

    if not payment_entry and not commitment:

        frappe.throw("Allocation scope is required.")

    filters = [
        "allocation_status = 'Active'"
    ]

    values = []

    if payment_entry:

        filters.append("payment_entry = %s")

        values.append(payment_entry)

    if commitment:

        filters.append("commitment = %s")

        values.append(commitment)

    query = (

        "SELECT * FROM `tabRecovery Payment Allocation` "

        "WHERE " + " AND ".join(filters)

        + " ORDER BY name"

    )

    if lock:

        query += " FOR UPDATE"

    return frappe.db.sql(

        query,

        tuple(values),

        as_dict=True,

    )


def get_commitment(
    name,
    account,
    lock=False,
    allow_cancelled=False,
):

    document = frappe.get_doc(

        COMMITMENT,

        name,

        for_update=lock,

    )

    if (

        document.company != account.company

        or document.customer != account.customer

        or document.recovery_account != account.name

    ):

        frappe.throw(

            "Commitment scope mismatch.",

            frappe.PermissionError,

        )

    statuses = (
        MATCHABLE + ("Cancelled",)
        if allow_cancelled
        else MATCHABLE
    )

    if document.commitment_status not in statuses:

        frappe.throw(
            "Commitment cannot receive allocations."
        )

    if document.commitment_type not in (

        "Legacy",

        "One-time",

        "Recurring Installment",

    ):

        frappe.throw("Unknown commitment type.")

    return document


def commitment_received(document, lock=False):

    rows = active_allocations(

        commitment=document.name,

        lock=lock,

    )

    total = service.ZERO

    for row in rows:

        if (

            row.company != document.company

            or row.customer != document.customer

        ):

            frappe.throw("Allocation scope mismatch.")

        total += service.money(

            row.allocated_amount,

            positive=True,

        )

    promised = service.money(

        document.promised_amount,

        positive=True,

    )

    if total > promised:

        frappe.throw(
            "Allocation total exceeds commitment."
        )

    return total


def financial_values(document, received):

    promised = service.money(

        document.promised_amount,

        positive=True,

    )

    received = service.money(received)

    if received > promised:

        frappe.throw(
            "Payment exceeds promised amount."
        )

    remaining = promised - received

    due = getdate(document.promised_date)

    current = getdate(today())

    if remaining == service.ZERO:

        status = "Completed"

    elif current > due:

        status = (

            "Partially Paid - Overdue"

            if received > service.ZERO

            else "Broken Promise"

        )

    elif received > service.ZERO:

        status = "Partially Paid"

    elif current == due:

        status = "Due Today"

    else:

        status = "Upcoming"

    return {

        "received_amount": float(received),

        "remaining_amount": float(remaining),

        "commitment_status": status,

        "last_checked": now_datetime(),

    }


def sync_commitment(document):

    received = commitment_received(

        document,

        lock=True,

    )

    values = financial_values(
        document, received
    )

    if document.commitment_status == "Cancelled":

        values["commitment_status"] = "Cancelled"

    service.save_financial_update(

        document,

        values,

    )

    return values


def effective_purpose(document):

    if document.commitment_type == "Legacy":

        return "GENERAL_RECOVERY"

    if document.purpose_code not in service.PURPOSES:

        frappe.throw("Commitment purpose is invalid.")

    return document.purpose_code


def validate_dates(
    document,
    payment,
    settings,
    source,
):

    date = getdate(payment.posting_date)

    earliest = getdate(document.commitment_date)

    if document.commitment_type == "Recurring Installment":

        parent = frappe.get_doc(

            "Recurring Payment Agreement",

            document.recurring_agreement,

        )

        if (

            parent.company != document.company

            or parent.customer != document.customer

            or parent.recovery_account
                != document.recovery_account

        ):

            frappe.throw("Agreement scope mismatch.")

        earliest = getdate(parent.start_date)

    if date < earliest:

        frappe.throw(
            "Payment predates the commitment or agreement."
        )

    if (

        date < getdate(document.promised_date)

        and not settings.enable_advance_allocation

    ):

        frappe.throw("Advance allocation is disabled.")

    if (

        source == "Automatic"

        and date == earliest

    ):

        frappe.throw(
            "Same-day payment requires explicit review."
        )


def prepare(
    payment_entry,
    allocations,
    reason,
    lock=False,
    source="Manual",
):

    settings = get_settings()

    validate_feature(settings)

    reason = service.text(

        reason,

        "allocation reason",

        maximum=1000,

    )

    if isinstance(allocations, str):

        allocations = frappe.parse_json(allocations)

    if (

        not isinstance(allocations, list)

        or not 1 <= len(allocations) <= 100

    ):

        frappe.throw(
            "Provide between 1 and 100 allocations."
        )

    account, payment = get_payment_context(

        payment_entry,

        settings,

        lock=lock,

    )

    capacity = payment_capacity(

        payment,

        settings,

    )

    existing = active_allocations(

        payment_entry=payment.name,

        lock=lock,

    )

    payment_used = service.ZERO

    invoice_used = defaultdict(

        lambda: service.ZERO

    )

    existing_targets = set()

    for row in existing:

        if (

            row.company != account.company

            or row.customer != account.customer

        ):

            frappe.throw(
                "Existing payment allocation requires review."
            )

        amount = service.money(

            row.allocated_amount,

            positive=True,

        )

        payment_used += amount

        existing_targets.add(row.commitment)

        if row.reference_invoice:

            invoice_used[row.reference_invoice] += amount

    if payment_used > capacity["total"]:

        frappe.throw(
            "Existing allocations exceed actual payment."
        )

    for invoice, amount in invoice_used.items():

        if amount > capacity["invoices"].get(
            invoice, service.ZERO
        ):

            frappe.throw(
                "Existing invoice allocations require review."
            )

    available = capacity["total"] - payment_used

    requested = service.ZERO

    plan = []

    seen = set()

    for item in allocations:

        if not isinstance(item, dict):

            frappe.throw("Invalid allocation row.")

        if set(item) != {"commitment", "amount"}:

            frappe.throw("Invalid allocation fields.")

        name = service.text(

            item.get("commitment"),

            "commitment",

        )

        if name in seen:

            frappe.throw(
                "Duplicate commitment in allocation request."
            )

        seen.add(name)

        document = get_commitment(

            name,

            account,

            lock=lock,

        )

        amount = service.money(

            item["amount"],

            positive=True,

        )

        validate_dates(

            document,

            payment,

            settings,

            source,

        )

        validate_previous_payment_history(
            document,
            settings,
            lock=lock,
        )

        received = commitment_received(

            document,

            lock=lock,

        )

        promised = service.money(

            document.promised_amount,

            positive=True,

        )

        if (

            received != service.money(

                document.received_amount or 0

            )

            or promised - received != service.money(

                document.remaining_amount or 0

            )

        ):

            frappe.throw(
                "Commitment requires reconciliation."
            )

        if amount > promised - received:

            frappe.throw(
                "Allocation exceeds remaining commitment."
            )

        purpose = effective_purpose(document)

        invoice = document.purpose_invoice

        if (

            document.commitment_currency

            and document.commitment_currency
                != capacity["currency"]

        ):

            frappe.throw(
                "Commitment currency mismatch."
            )

        if purpose in service.INVOICE_PURPOSES:

            if not invoice:

                frappe.throw(
                    "Commitment invoice reference is missing."
                )

            invoice_remaining = (

                capacity["invoices"].get(
                    invoice, service.ZERO
                )

                - invoice_used[invoice]

            )

            if amount > invoice_remaining:

                frappe.throw(
                    "Allocation exceeds payment invoice reference."
                )

            invoice_used[invoice] += amount

        elif source == "Automatic":

            frappe.throw(
                "Unconfirmed general or settlement purpose "
                "requires manual allocation."
            )

        requested += amount

        plan.append({

            "document": document,

            "amount": amount,

            "purpose": purpose,

            "invoice": invoice,

        })

    if (

        len(existing_targets | seen) > 1

        and not settings.enable_split_allocation

    ):

        frappe.throw("Split allocation is disabled.")

    if requested > available:

        frappe.throw(
            "Allocation exceeds remaining payment capacity."
        )

    validate_instruction_access(
        payment,
        plan,
        requested,
        payment_used,
        lock=lock,
    )

    return {

        "account": account,

        "payment": payment,

        "capacity": capacity,

        "plan": plan,

        "reason": reason,

        "source": source,

        "payment_used": payment_used,

        "requested": requested,

        "available_after": available - requested,

    }


def public_result(prepared):

    return {

        "payment_entry": prepared["payment"].name,

        "payment_amount": float(

            prepared["capacity"]["total"]

        ),

        "previously_allocated": float(

            prepared["payment_used"]

        ),

        "requested": float(

            prepared["requested"]

        ),

        "remaining_payment": float(

            prepared["available_after"]

        ),

        "allocations": [

            {

                "commitment": row["document"].name,

                "amount": float(row["amount"]),

                "purpose_code": row["purpose"],

                "reference_invoice": row["invoice"],

            }

            for row in prepared["plan"]

        ],

    }


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def preview_allocation(
    payment_entry,
    allocations,
    reason,
    company=None,
):

    return {

        "status": "VALIDATED",

        **public_result(

            prepare(

                payment_entry,

                allocations,

                reason,

            )

        ),

    }


def save_authorized(document):

    token = AUTHORIZED_ALLOCATION.set(document)

    try:

        if document.is_new():

            document.insert(
                ignore_permissions=True
            )

        else:

            document.save(
                ignore_permissions=True
            )

    finally:

        AUTHORIZED_ALLOCATION.reset(token)


def validate_document(document):

    if AUTHORIZED_ALLOCATION.get() is not document:

        frappe.throw(

            "Use the authorized allocation service.",

            frappe.PermissionError,

        )

    service.money(

        document.allocated_amount,

        positive=True,

    )

    if document.is_new():

        if (

            document.allocation_status != "Active"

            or not document.allocation_key

            or not document.allocated_by

            or not document.allocation_reason

        ):

            frappe.throw(
                "Invalid allocation creation."
            )

        return

    before = document.get_doc_before_save()

    if not before:

        frappe.throw(
            "Original allocation is unavailable."
        )

    allowed = {

        "allocation_status",

        "reversed_by",

        "reversed_on",

        "reversal_reason",

        "modified",

        "modified_by",

    }

    for field in document.meta.fields:

        name = field.fieldname

        if name not in allowed:

            if document.get(name) != before.get(name):

                frappe.throw(

                    "Immutable allocation field: " + name

                )

    if (

        before.allocation_status != "Active"

        or document.allocation_status != "Reversed"

        or not document.reversed_by

        or not document.reversed_on

        or not document.reversal_reason

    ):

        frappe.throw("Invalid allocation reversal.")


def apply(
    payment_entry,
    allocations,
    reason,
    request_id,
    source="Manual",
):

    request_id = service.text(
        request_id,
        "allocation request identity",
    )

    savepoint = "apply_recovery_allocation"

    frappe.db.savepoint(savepoint)

    try:

        prepared = prepare(

            payment_entry,

            allocations,

            reason,

            lock=True,

            source=source,

        )

        created = []

        for row in prepared["plan"]:

            commitment = row["document"]

            key = hashlib.sha256(

                json.dumps(

                    [

                        payment_entry,

                        commitment.name,

                        request_id,

                    ],

                    separators=(",", ":"),

                ).encode("utf-8")

            ).hexdigest()

            if frappe.db.exists(

                DT,

                {"allocation_key": key},

            ):

                frappe.throw(
                    "Allocation request already processed."
                )

            document = frappe.get_doc({

                "doctype": DT,

                "commitment": commitment.name,

                "payment_entry": payment_entry,

                "company": commitment.company,

                "customer": commitment.customer,

                "posting_date":

                    prepared["payment"].posting_date,

                "allocated_amount": float(

                    row["amount"]

                ),

                "allocation_status": "Active",

                "allocated_on": now_datetime(),

                "allocated_by": frappe.session.user,

                "allocation_key": key,

                "allocation_source": source,

                "purpose_code": row["purpose"],

                "reference_invoice": row["invoice"],

                "allocation_reason": prepared["reason"],

                "remarks": "Purpose-aware recovery allocation.",

            })

            save_authorized(document)

            created.append(document.name)

        updated = {}

        for row in prepared["plan"]:

            document = row["document"]

            updated[document.name] = sync_commitment(

                document

            )

        return {

            "status": "SUCCESS",

            "created": created,

            "updated_commitments": updated,

            **public_result(prepared),

        }

    except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
        # InnoDB may destroy savepoints; preserve the conflict for the owner.
        raise

    except Exception:

        frappe.db.rollback(
            save_point=savepoint
        )

        raise


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def allocate_payment(
    payment_entry,
    allocations,
    reason,
    request_id,
    company=None,
):

    return apply(

        payment_entry,

        allocations,

        reason,

        request_id,

        source="Manual",

    )


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def reverse_allocation(
    allocation,
    reason,
    company=None,
):

    settings = get_settings()

    validate_feature(settings)

    reason = service.text(

        reason,

        "reversal reason",

        maximum=1000,

    )

    savepoint = "reverse_recovery_allocation"

    frappe.db.savepoint(savepoint)

    try:

        initial = frappe.get_doc(

            DT,

            allocation,

        )

        account, payment = get_payment_context(

            initial.payment_entry,

            settings,

            lock=True,

        )

        document = frappe.get_doc(

            DT,

            allocation,

            for_update=True,

        )

        if document.payment_entry != payment.name:

            frappe.throw("Allocation payment mismatch.")

        if document.allocation_status != "Active":

            frappe.throw(
                "Allocation is already reversed."
            )

        commitment = get_commitment(
            document.commitment,
            account,
            lock=True,
            allow_cancelled=True,
        )

        if (

            document.company != account.company

            or document.customer != account.customer

        ):

            frappe.throw(
                "Allocation scope mismatch."
            )

        document.allocation_status = "Reversed"

        document.reversed_by = frappe.session.user

        document.reversed_on = now_datetime()

        document.reversal_reason = reason

        save_authorized(document)

        values = sync_commitment(commitment)

        if (
            commitment.commitment_type == "Recurring Installment"
            and commitment.recurring_agreement
            and service.money(values["remaining_amount"]) > service.ZERO
        ):

            from payment_recovery.commitments import (
                agreements,
                generation,
            )

            parent = frappe.get_doc(
                agreements.DT,
                commitment.recurring_agreement,
                for_update=True,
            )

            if (
                parent.company != commitment.company
                or parent.customer != commitment.customer
                or parent.recovery_account != commitment.recovery_account
            ):

                frappe.throw(
                    "Reversal agreement scope mismatch."
                )

            if parent.agreement_status == "Completed":

                parent.agreement_status = "Suspended"

                parent.status_reason = (
                    "Completed agreement requires review following "
                    "payment allocation reversal " + document.name
                )

                agreements.save_authorized(parent)

                generation.reconcile(
                    parent,
                    lock=True,
                )

                values["agreement_reopened_for_review"] = parent.name


        return {

            "status": "REVERSED",

            "allocation": document.name,

            "commitment": commitment.name,

            **values,

        }

    except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
        # InnoDB may destroy savepoints; preserve the conflict for the owner.
        raise

    except Exception:

        frappe.db.rollback(
            save_point=savepoint
        )

        raise


def prepare_invoice_matching(payment_entry, lock=False):

    settings = get_settings()

    validate_feature(settings)

    if not settings.enable_auto_invoice_matching:

        frappe.throw(
            "Automatic invoice matching is disabled."
        )

    account, payment = get_payment_context(

        payment_entry,

        settings,

        lock=lock,

    )

    capacity = payment_capacity(payment, settings)

    existing = active_allocations(

        payment_entry=payment.name,

        lock=lock,

    )

    suffix = " FOR UPDATE" if lock else ""

    history = frappe.db.sql(

        """
        SELECT name, allocation_status
        FROM `tabRecovery Payment Allocation`
        WHERE payment_entry = %s
        ORDER BY name
        """ + suffix,

        (payment.name,),

        as_dict=True,

    )

    review = []

    plan = []

    payment_used = sum(

        (
            service.money(row.allocated_amount)
            for row in existing
        ),

        service.ZERO,

    )

    available = capacity["total"] - payment_used

    if available < service.ZERO:

        frappe.throw(
            "Existing allocations exceed payment capacity."
        )

    result = {

        "payment_entry": payment.name,

        "payment_amount": float(capacity["total"]),

        "previously_allocated": float(payment_used),

        "allocations": plan,

        "review": review,

    }

    if frappe.db.sql(
        "SELECT name FROM `tabRecovery Payment Instruction` "
        "WHERE payment_entry = %s" + suffix,
        (payment.name,),
    ):
        review.append("Payment has confirmed instruction history.")
        return result

    if any(

        row.allocation_status == "Reversed"

        for row in history

    ):

        review.append(
            "Payment contains reversal history. "
            "Manual confirmation required."
        )

        return result

    if any(

        not row.reference_invoice

        for row in existing

    ):

        review.append(
            "Payment already allocated to a non-invoice "
            "recovery purpose."
        )

        return result

    if not capacity["invoices"]:

        review.append(
            "No confirmed invoice-specific payment reference."
        )

        return result

    targets = {

        row.commitment

        for row in existing

    }

    invoice_available = dict(
        capacity["invoices"]
    )

    for row in existing:

        if (

            row.company != account.company

            or row.customer != account.customer

        ):

            frappe.throw(
                "Existing allocation scope mismatch."
            )

        invoice = row.reference_invoice

        invoice_available[invoice] = (

            invoice_available.get(
                invoice, service.ZERO
            )

            - service.money(row.allocated_amount)

        )

        if invoice_available[invoice] < service.ZERO:

            frappe.throw(
                "Existing invoice allocations exceed reference."
            )

    rows = service.get_active_commitments(

        account,

        lock=lock,

    )

    rows.sort(

        key=lambda row: (

            getdate(row.promised_date),

            row.name,

        )

    )

    for row in rows:

        if available <= service.ZERO:

            break

        if row.purpose_code not in service.INVOICE_PURPOSES:

            continue

        if row.purpose_invoice not in invoice_available:

            continue

        if invoice_available[row.purpose_invoice] <= service.ZERO:

            continue

        if (

            targets

            and row.name not in targets

            and not settings.enable_split_allocation

        ):

            continue

        document = get_commitment(

            row.name,

            account,

            lock=lock,

        )

        try:

            validate_dates(

                document,

                payment,

                settings,

                "Automatic",

            )

        except frappe.ValidationError as error:

            review.append({

                "commitment": row.name,

                "reason": str(error),

            })

            continue

        amount = min(

            available,

            invoice_available[row.purpose_invoice],

            service.money(row.remaining_amount),

        )

        if amount <= service.ZERO:

            continue

        plan.append({

            "commitment": row.name,

            "amount": float(amount),

        })

        available -= amount

        invoice_available[row.purpose_invoice] -= amount

        targets.add(row.name)

        if len(plan) >= 100:

            break

    result["remaining_payment"] = float(
        available
    )

    return result


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def preview_invoice_matching(payment_entry, company=None):

    return {

        "status": "VALIDATED",

        **prepare_invoice_matching(
            payment_entry
        ),

    }


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def match_invoice_payment(payment_entry, company=None):

    if frappe.db.exists(
        "Recovery Payment Instruction",
        {"payment_entry": payment_entry},
    ):

        settings = get_settings()

        validate_feature(settings)

        get_payment_context(
            payment_entry,
            settings,
            lock=True,
        )

        return {
            "status": "NO_ALLOCATION",
            "created": [],
            "review": [
                "Payment has confirmed instruction history."
            ],
        }

    prepared = prepare_invoice_matching(

        payment_entry,

        lock=True,

    )

    if not prepared["allocations"]:

        return {

            "status": "NO_ALLOCATION",

            **prepared,

        }

    request_id = hashlib.sha256(

        json.dumps(

            [

                payment_entry,

                prepared["allocations"],

                prepared["previously_allocated"],

            ],

            sort_keys=True,

        ).encode("utf-8")

    ).hexdigest()

    result = apply(

        payment_entry,

        prepared["allocations"],

        "Matched against submitted Payment Entry invoice references.",

        request_id,

        source="Automatic",

    )

    result["review"] = prepared["review"]

    return result


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def reconcile_payment(payment_entry, company=None):

    settings = get_settings()

    validate_feature(settings)

    savepoint = "reconcile_recovery_payment"

    frappe.db.savepoint(savepoint)

    try:

        account, payment = get_payment_context(

            payment_entry,

            settings,

            lock=True,

        )

        existing = active_allocations(

            payment_entry=payment.name,

            lock=True,

        )

        if not existing:

            return {

                "status": "NO_ALLOCATIONS",

                "reversed": [],

            }

        reversed_rows = []

        if payment.docstatus != 1:

            for row in existing:

                result = reverse_allocation(

                    row.name,

                    "Source Payment Entry is no longer submitted.",

                )

                reversed_rows.append(result)

            return {

                "status": "RECONCILED",

                "reversed": reversed_rows,

            }

        # A submitted payment may have been reconciled
        # or had accounting references changed.
        # Do not silently reverse valid payments when
        # currency or permissions require review.

        capacity = payment_capacity(

            payment,

            settings,

        )

        total = service.ZERO

        invoice_used = defaultdict(
            lambda: service.ZERO
        )

        for row in existing:

            if (

                row.company != account.company

                or row.customer != account.customer

            ):

                frappe.throw(
                    "Allocation scope mismatch."
                )

            amount = service.money(
                row.allocated_amount,
                positive=True,
            )

            total += amount

            if row.reference_invoice:

                invoice_used[row.reference_invoice] += amount

        review = []

        if total > capacity["total"]:

            review.append(
                "Active recovery allocations exceed payment."
            )

        for invoice, amount in invoice_used.items():

            if amount > capacity["invoices"].get(

                invoice,

                service.ZERO,

            ):

                review.append({

                    "invoice": invoice,

                    "reason":
                        "Accounting reference changed.",

                    "recovery_allocated": float(amount),

                })

        return {

            "status": (
                "REVIEW_REQUIRED"
                if review
                else "VALID"
            ),

            "active_allocated": float(total),

            "review": review,

            "reversed": [],

        }

    except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
        # InnoDB may destroy savepoints; preserve the conflict for the owner.
        raise

    except Exception:

        frappe.db.rollback(
            save_point=savepoint
        )

        raise


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def refresh_commitment_status(commitment, company=None):

    settings = get_settings()

    validate_feature(settings)

    if not settings.enable_commitment_status_sync:

        frappe.throw(
            "Commitment status synchronization is disabled."
        )

    initial = frappe.get_doc(

        COMMITMENT,

        commitment,

    )

    account = authorize_account(

        initial.recovery_account,

        settings,

        lock=True,

    )

    document = get_commitment(

        commitment,

        account,

        lock=True,

    )

    rows = active_allocations(

        commitment=document.name,

        lock=True,

    )

    for row in rows:

        result = reconcile_payment(

            row.payment_entry

        )

        if result["status"] == "REVIEW_REQUIRED":

            return {

                "status": "REVIEW_REQUIRED",

                "commitment": commitment,

                "review": result["review"],

            }

    document = get_commitment(

        commitment,

        account,

        lock=True,

    )

    return {

        "status": "SUCCESS",

        "commitment": commitment,

        **sync_commitment(document),

    }


def prepare_confirmed_purpose(
    payment_entry,
    purpose_code,
    reason,
    recurring_agreement=None,
    target_commitment=None,
    lock=False,
):

    settings = get_settings()

    validate_feature(settings)

    reason = service.text(
        reason,
        "confirmed payment purpose",
        maximum=1000,
    )

    allowed = service.PURPOSES

    if purpose_code not in allowed:

        frappe.throw(
            "Select an eligible confirmed recovery purpose."
        )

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
            "Separate settlements require an explicit "
            "agreement or commitment."
        )

    account, payment = get_payment_context(
        payment_entry,
        settings,
        lock=lock,
    )

    capacity = payment_capacity(
        payment,
        settings,
    )

    invoice = None
    if purpose_code in service.INVOICE_PURPOSES:
        from payment_recovery.commitments import instructions

        invoice = instructions.validate_target(
            account, payment, purpose_code,
            recurring_agreement, target_commitment, lock=lock,
        )
        instructions.confirmed_limit(capacity, invoice)

    existing = active_allocations(
        payment_entry=payment.name,
        lock=lock,
    )

    used = service.ZERO

    targets = set()
    invoice_used = service.ZERO

    for row in existing:

        if (
            row.company != account.company
            or row.customer != account.customer
        ):

            frappe.throw(
                "Existing allocation scope mismatch."
            )

        used += service.money(
            row.allocated_amount,
            positive=True,
        )

        targets.add(row.commitment)
        if invoice and row.reference_invoice == invoice:
            invoice_used += service.money(row.allocated_amount, positive=True)

    available = capacity["total"] - used
    if invoice:
        available = min(available, capacity["invoices"][invoice] - invoice_used)

    if available < service.ZERO:

        frappe.throw(
            "Existing allocations exceed payment."
        )

    rows = service.get_active_commitments(
        account,
        lock=lock,
    )

    rows.sort(
        key=lambda row: (
            getdate(row.promised_date),
            row.name,
        )
    )

    plan = []

    review = []

    for row in rows:

        if available <= service.ZERO:

            break

        document = get_commitment(
            row.name,
            account,
            lock=lock,
        )

        if effective_purpose(document) != purpose_code:

            continue

        if (
            recurring_agreement
            and document.recurring_agreement
                != recurring_agreement
        ):

            continue

        if (
            target_commitment
            and document.name != target_commitment
        ):

            continue

        if (document.purpose_invoice or None) != invoice:

            continue

        if (
            targets
            and document.name not in targets
            and not settings.enable_split_allocation
        ):

            continue

        try:

            validate_dates(
                document,
                payment,
                settings,
                "Manual",
            )

        except frappe.ValidationError as error:

            review.append({
                "commitment": document.name,
                "reason": str(error),
            })

            continue

        received = commitment_received(
            document,
            lock=lock,
        )

        remaining = (
            service.money(document.promised_amount)
            - received
        )

        if (
            received != service.money(
                document.received_amount or 0
            )
            or remaining != service.money(
                document.remaining_amount or 0
            )
        ):

            frappe.throw(
                "Commitment requires reconciliation."
            )

        amount = min(
            available,
            remaining,
        )

        if amount <= service.ZERO:

            continue

        plan.append({
            "commitment": document.name,
            "amount": float(amount),
        })

        available -= amount

        targets.add(document.name)

        if len(plan) >= 100:

            break

    return {
        "payment_entry": payment.name,
        "purpose_code": purpose_code,
        "reason": reason,
        "payment_amount": float(capacity["total"]),
        "previously_allocated": float(used),
        "allocations": plan,
        "remaining_payment": float(available),
        "review": review,
    }


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def preview_confirmed_purpose(
    payment_entry,
    purpose_code,
    reason,
    recurring_agreement=None,
    target_commitment=None,
    company=None,
):

    return {
        "status": "VALIDATED",
        **prepare_confirmed_purpose(
            payment_entry,
            purpose_code,
            reason,
            recurring_agreement,
            target_commitment,
        ),
    }


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def allocate_confirmed_purpose(
    payment_entry,
    purpose_code,
    reason,
    request_id,
    recurring_agreement=None,
    target_commitment=None,
    company=None,
):

    prepared = prepare_confirmed_purpose(
        payment_entry,
        purpose_code,
        reason,
        recurring_agreement,
        target_commitment,
        lock=True,
    )

    if not prepared["allocations"]:

        return {
            "status": "NO_ALLOCATION",
            **prepared,
        }

    result = apply(
        payment_entry,
        prepared["allocations"],
        reason,
        request_id,
        source="Manual",
    )

    result["confirmed_purpose"] = purpose_code

    result["review"] = prepared["review"]

    return result
