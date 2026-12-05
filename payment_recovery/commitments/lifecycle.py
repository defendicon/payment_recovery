import hmac
import json

from contextvars import ContextVar

from payment_recovery.configuration.scope import company_endpoint
import frappe

from frappe.utils import (
    today,
    getdate,
    now_datetime,
)

from payment_recovery.commitments import (
    service,
    agreements,
    generation,
    allocation,
)

from payment_recovery.recovery import get_settings

from payment_recovery.security.policies import require_account


DT = "Recovery Lifecycle Request"

COMMITMENT = "Customer Payment Commitment"

AGREEMENT = "Recurring Payment Agreement"

AUTHORIZED_REQUEST = ContextVar(
    "authorized_lifecycle_request",
    default=None,
)

AUTHORIZED_CHANGE = ContextVar(
    "authorized_lifecycle_change",
    default=None,
)

COMMITMENT_ACTIONS = {

    "Reschedule Commitment",

    "Revise Commitment",

    "Cancel Commitment",

}

AGREEMENT_ACTIONS = {

    "Suspend Agreement",

    "Resume Agreement",

    "Cancel Agreement",

    "Expire Agreement",

    "Complete Agreement",

    "Revise Agreement Schedule",

}


def validate_feature(settings, reference_doctype, action):

    service.validate_feature_access(settings)

    if reference_doctype == COMMITMENT:

        if not settings.enable_commitment_lifecycle:

            frappe.throw(
                "Commitment lifecycle management is disabled."
            )

        if action not in COMMITMENT_ACTIONS:

            frappe.throw("Invalid commitment action.")

        if (
            action == "Revise Commitment"
            and not settings.enable_commitment_amount_revision
        ):

            frappe.throw("Commitment amount revision is disabled.")

    elif reference_doctype == AGREEMENT:

        agreements.validate_feature(settings)

        if not settings.enable_agreement_lifecycle:

            frappe.throw(
                "Agreement lifecycle management is disabled."
            )

        if action not in AGREEMENT_ACTIONS:

            frappe.throw("Invalid agreement action.")

        if (
            action == "Revise Agreement Schedule"
            and not settings.enable_agreement_schedule_revision
        ):

            frappe.throw(
                "Agreement schedule revision is disabled."
            )

    else:

        frappe.throw("Invalid lifecycle reference type.")


def snapshot(document):

    common = {

        "reference_doctype": document.doctype,

        "reference_name": document.name,

        "recovery_account": document.recovery_account,

        "company": document.company,

        "customer": document.customer,

    }

    if document.doctype == COMMITMENT:

        common.update({

            "commitment_type": document.commitment_type,

            "commitment_status": document.commitment_status,

            "promised_amount": str(
                service.money(document.promised_amount)
            ),

            "received_amount": str(
                service.money(document.received_amount or 0)
            ),

            "remaining_amount": str(
                service.money(document.remaining_amount or 0)
            ),

            "promised_date": str(
                document.promised_date
            ),

            "purpose_code": document.purpose_code,

            "purpose_invoice": document.purpose_invoice,

            "recurring_agreement":
                document.recurring_agreement,

        })

    else:

        history = generation.reconcile(document)

        common.update({

            "agreement_status":
                document.agreement_status,

            "schedule_fingerprint":
                document.schedule_fingerprint,

            "generated_count":
                history["generated_count"],

            "generated_principal": str(
                history["generated_principal"]
            ),

            "generated_unpaid": str(
                history["generated_unpaid"]
            ),

            "parent_reserved": str(
                history["parent_reserved"]
            ),

            "installments": [

                {

                    "name": row.name,

                    "status": row.commitment_status,

                    "promised_date": str(
                        row.promised_date
                    ),

                    "scheduled_due_date": str(
                        row.scheduled_due_date
                    ),

                    "promised_amount": str(
                        service.money(row.promised_amount)
                    ),

                    "received_amount": str(
                        service.money(row.received_amount or 0)
                    ),

                    "remaining_amount": str(
                        service.money(row.remaining_amount or 0)
                    ),

                }

                for row in history["children"]

            ],

        })

    return common


def get_reference(
    reference_doctype,
    reference_name,
    settings,
    reviewer=False,
    lock=False,
):

    if reference_doctype not in (
        COMMITMENT,
        AGREEMENT,
    ):

        frappe.throw("Invalid lifecycle reference.")

    reference_name = service.text(
        reference_name,
        "reference name",
    )

    initial = frappe.get_doc(
        reference_doctype,
        reference_name,
    )

    account = frappe.get_doc(

        service.ACCOUNT,

        initial.recovery_account,

        for_update=lock,

    )

    require_account(

        account,

        "approve_credit"
        if reviewer
        else "create_commitment",

    )

    account.check_permission("read")

    frappe.get_doc(
        "Customer",
        account.customer,
    ).check_permission("read")

    document = frappe.get_doc(

        reference_doctype,

        reference_name,

        for_update=lock,

    )

    if (

        account.company != settings.company

        or document.company != account.company

        or document.customer != account.customer

        or document.recovery_account != account.name

    ):

        frappe.throw(
            "Lifecycle reference scope mismatch.",
            frappe.PermissionError,
        )

    return account, document


def check_instruction_conflicts(document):

    filters = {

        "instruction_status": "Active",

    }

    if document.doctype == COMMITMENT:

        filters["target_commitment"] = document.name

    else:

        filters["recurring_agreement"] = document.name

    if frappe.db.exists(
        "Recovery Payment Instruction",
        filters,
    ):

        frappe.throw(
            "Resolve active targeted payment instructions first."
        )


def normalize_changes(
    document,
    action,
    changes,
):

    if isinstance(changes, str):

        changes = frappe.parse_json(changes)

    if changes is None:

        changes = {}

    if not isinstance(changes, dict):

        frappe.throw("Invalid proposed changes.")

    if action == "Reschedule Commitment":

        if set(changes) != {"promised_date"}:

            frappe.throw(
                "Provide only the revised promised date."
            )

        due = getdate(changes["promised_date"])

        if due < getdate(today()):

            frappe.throw("Revised date cannot be in the past.")

        if due == getdate(document.promised_date):

            frappe.throw("Promised date is unchanged.")

        return {
            "promised_date": str(due)
        }

    if action == "Revise Commitment":

        if set(changes) != {"promised_amount"}:

            frappe.throw(
                "Provide only the revised promised amount."
            )

        amount = service.money(
            changes["promised_amount"],
            positive=True,
        )

        if amount == service.money(
            document.promised_amount
        ):

            frappe.throw("Promised amount is unchanged.")

        return {
            "promised_amount": str(amount)
        }

    if action == "Revise Agreement Schedule":

        return changes

    if changes:

        frappe.throw(
            "This action does not accept financial changes."
        )

    return {}


def validate_commitment_action(
    account,
    document,
    action,
    changes,
    settings,
    lock=False,
):

    if document.commitment_status not in service.ACTIVE_STATUSES:

        frappe.throw(
            "Only active commitments can be revised or cancelled."
        )

    if document.commitment_type not in (
        "Legacy",
        "One-time",
        "Recurring Installment",
    ):

        frappe.throw("Unsupported commitment type.")

    if document.commitment_type == "Recurring Installment":

        parent = frappe.get_doc(
            AGREEMENT,
            document.recurring_agreement,
            for_update=lock,
        )

        if (
            parent.company != account.company
            or parent.customer != account.customer
            or parent.recovery_account != account.name
        ):

            frappe.throw("Installment agreement scope mismatch.")

        generation.reconcile(
            parent,
            lock=lock,
        )

        if action == "Revise Commitment":

            frappe.throw(
                "Recurring installment principal is immutable. "
                "Use agreement schedule revision for future installments."
            )

        if parent.agreement_status == "Completed":

            frappe.throw(
                "Completed agreement requires financial reconciliation."
            )

        if action == "Cancel Commitment":

            check_instruction_conflicts(parent)


    received = allocation.commitment_received(
        document,
        lock=lock,
    )

    if received != service.money(
        document.received_amount or 0
    ):

        frappe.throw(
            "Commitment allocation history requires reconciliation."
        )

    original = service.money(
        document.promised_amount,
        positive=True,
    )

    if (
        original - received
        != service.money(document.remaining_amount or 0)
    ):

        frappe.throw("Commitment remaining amount mismatch.")

    allocation.validate_previous_payment_history(
        document,
        settings,
        lock=lock,
    )

    if action == "Cancel Commitment":

        check_instruction_conflicts(document)

        return

    if action == "Reschedule Commitment":

        return

    revised = service.money(
        changes["promised_amount"],
        positive=True,
    )

    if revised < received:

        frappe.throw(
            "Revised amount cannot be below received amount."
        )

    check_instruction_conflicts(document)

    additional = revised - original

    if additional <= service.ZERO:

        return

    rows = service.get_active_commitments(
        account,
        lock=lock,
    )

    parents = agreements.reserved_agreements(
        account,
        lock=lock,
    )

    rows += agreements.reservation_rows(parents)

    service.calculate_capacity(

        service.live_outstanding(
            account,
            settings, lock=lock,
        ),

        rows,

        additional,

    )

    if document.purpose_invoice:

        currency = agreements.get_currency(
            account,
            settings,
        )

        service.validate_invoice(

            account,

            settings,

            currency,

            {

                "purpose_invoice":
                    document.purpose_invoice,

                "purpose_code":
                    document.purpose_code,

                "promised_amount":
                    additional,

            },

            rows,

            lock,

        )


def validate_agreement_action(
    account,
    document,
    action,
    settings,
    lock=False,
):

    history = generation.reconcile(
        document,
        lock=lock,
    )

    status = document.agreement_status

    allowed = {

        "Suspend Agreement": {"Active"},

        "Resume Agreement": {"Suspended"},

        "Cancel Agreement": {
            "Pending Approval",
            "Approved",
            "Active",
            "Suspended",
        },

        "Expire Agreement": {
            "Active",
            "Suspended",
        },

        "Complete Agreement": {
            "Active",
            "Suspended",
        },

    }

    if status not in allowed.get(action, set()):

        frappe.throw(
            "Invalid agreement lifecycle transition."
        )

    if action == "Expire Agreement":

        if getdate(today()) <= getdate(
            document.end_date
        ):

            frappe.throw(
                "Agreement has not expired."
            )

    if action == "Complete Agreement":

        if (
            history["generated_count"]
                != document.scheduled_installments
            or history["generated_unpaid"] != service.ZERO
            or history["parent_reserved"] != service.ZERO
            or history["cancelled_count"] != 0
        ):

            frappe.throw(
                "Agreement still has unfulfilled installments."
            )

        for row in history["children"]:

            child = frappe.get_doc(
                COMMITMENT,
                row.name,
                for_update=lock,
            )

            if (
                allocation.commitment_received(
                    child,
                    lock=lock,
                )
                != service.money(child.promised_amount)
            ):

                frappe.throw(
                    "Agreement payment history is incomplete."
                )

            allocation.validate_previous_payment_history(
                child,
                settings,
                lock=lock,
            )

    if action in (

        "Cancel Agreement",

        "Expire Agreement",

        "Complete Agreement",

    ):

        check_instruction_conflicts(document)

    if action == "Resume Agreement":

        if account.recovery_status != "Active":

            frappe.throw("Recovery account is not active.")

        if getdate(today()) > getdate(
            document.end_date
        ):

            frappe.throw(
                "Expired agreement cannot be resumed."
            )

        if agreements.get_currency(
            account,
            settings,
        ) != document.currency:

            frappe.throw("Agreement currency changed.")

        rows = service.get_active_commitments(
            account,
            lock=lock,
        )

        parents = agreements.reserved_agreements(
            account,
            lock=lock,
        )

        rows += agreements.reservation_rows(
            parents
        )

        capacity = service.calculate_capacity(

            service.live_outstanding(
                account,
                settings, lock=lock,
            ),

            rows,

            service.ZERO,

        )

        if capacity["reserved"] > capacity["outstanding"]:

            frappe.throw(
                "Agreement reservations require financial review."
            )

        if document.purpose_invoice:

            invoice_capacity = service.validate_invoice(

                account,

                settings,

                document.currency,

                {

                    "purpose_invoice":
                        document.purpose_invoice,

                    "purpose_code":
                        document.purpose_code,

                    "promised_amount":
                        service.ZERO,

                },

                rows,

                lock,

            )

            if (
                invoice_capacity["reserved"]
                > invoice_capacity["outstanding"]
            ):

                frappe.throw(
                    "Invoice reservations require review."
                )


def prepare(
    reference_doctype,
    reference_name,
    action,
    changes=None,
    reviewer=False,
    lock=False,
):

    settings = get_settings()

    validate_feature(
        settings,
        reference_doctype,
        action,
    )

    account, document = get_reference(

        reference_doctype,

        reference_name,

        settings,

        reviewer=reviewer,

        lock=lock,

    )

    changes = normalize_changes(

        document,

        action,

        changes,

    )

    if reference_doctype == COMMITMENT:

        validate_commitment_action(

            account,

            document,

            action,

            changes,

            settings,

            lock=lock,

        )

    elif action == "Revise Agreement Schedule":

        from payment_recovery.commitments.schedule_revision import (
            prepare_revision,
        )

        prepare_revision(
            account,
            document,
            changes,
            settings,
            lock=lock,
        )

    else:

        validate_agreement_action(

            account,

            document,

            action,

            settings,

            lock=lock,

        )

    original = snapshot(document)

    return {

        "account": account,

        "document": document,

        "original": original,

        "changes": changes,

        "reference_fingerprint":
            agreements.fingerprint(original),

    }


def save_request(document):

    token = AUTHORIZED_REQUEST.set(document)

    try:

        if document.is_new():

            document.insert(ignore_permissions=True)

        else:

            document.save(ignore_permissions=True)

    finally:

        AUTHORIZED_REQUEST.reset(token)


def validate_request_document(document):

    if AUTHORIZED_REQUEST.get() is not document:

        frappe.throw(
            "Use the authorized lifecycle request service.",
            frappe.PermissionError,
        )

    if document.is_new():

        if document.request_status != "Pending Approval":

            frappe.throw("Invalid initial request status.")

        return

    before = document.get_doc_before_save()

    if not before:

        frappe.throw("Original lifecycle request unavailable.")

    allowed = {

        "request_status",

        "reviewed_by",

        "reviewed_on",

        "review_reason",

        "execution_result",

    }

    for field in document.meta.fields:

        name = field.fieldname

        if name not in allowed:

            if document.get(name) != before.get(name):

                frappe.throw(
                    "Immutable lifecycle request field: " + name
                )

    if (

        before.request_status != "Pending Approval"

        or document.request_status not in (
            "Applied",
            "Rejected",
            "Withdrawn",
        )

        or not document.reviewed_by

        or not document.review_reason

        or not document.reviewed_on

    ):

        frappe.throw("Invalid lifecycle request transition.")

    if (

        document.request_status != "Withdrawn"

        and document.reviewed_by == document.requested_by

    ):

        frappe.throw(
            "Self approval or rejection is prohibited.",
            frappe.PermissionError,
        )


def request_payload(document):

    return {

        "reference_doctype": document.reference_doctype,

        "reference_name": document.reference_name,

        "recovery_account": document.recovery_account,

        "company": document.company,

        "customer": document.customer,

        "requested_action": document.requested_action,

        "request_reason": document.request_reason,

        "original_snapshot": document.original_snapshot,

        "proposed_changes": document.proposed_changes,

        "reference_fingerprint":
            document.reference_fingerprint,

        "requested_by": document.requested_by,

    }


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def preview_request(
    reference_doctype,
    reference_name,
    action,
    changes=None,
    company=None,
):

    prepared = prepare(

        reference_doctype,

        reference_name,

        action,

        changes,

    )

    return {

        "status": "VALIDATED",

        "original": prepared["original"],

        "proposed_changes": prepared["changes"],

        "reference_fingerprint":
            prepared["reference_fingerprint"],

    }


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def create_request(
    reference_doctype,
    reference_name,
    action,
    reason,
    expected_fingerprint,
    changes=None,
    company=None,
):

    reason = service.text(
        reason,
        "lifecycle request reason",
        maximum=2000,
    )

    prepared = prepare(

        reference_doctype,

        reference_name,

        action,

        changes,

        lock=True,

    )

    if not hmac.compare_digest(

        prepared["reference_fingerprint"],

        str(expected_fingerprint or ""),

    ):

        frappe.throw(
            "Reference changed after lifecycle preview."
        )

    if frappe.db.exists(

        DT,

        {

            "reference_doctype": reference_doctype,

            "reference_name": reference_name,

            "request_status": "Pending Approval",

        },

    ):

        frappe.throw(
            "A pending lifecycle request already exists."
        )

    account = prepared["account"]

    document = frappe.get_doc({

        "doctype": DT,

        "reference_doctype": reference_doctype,

        "reference_name": reference_name,

        "recovery_account": account.name,

        "company": account.company,

        "customer": account.customer,

        "requested_action": action,

        "request_status": "Pending Approval",

        "request_reason": reason,

        "original_snapshot":
            agreements.canonical(
                prepared["original"]
            ),

        "proposed_changes":
            agreements.canonical(
                prepared["changes"]
            ),

        "reference_fingerprint":
            prepared["reference_fingerprint"],

        "requested_by": frappe.session.user,

        "requested_on": now_datetime(),

    })

    document.request_fingerprint = (
        agreements.fingerprint(
            request_payload(document)
        )
    )

    save_request(document)

    return {

        "status": "CREATED",

        "request": document.name,

        "request_status": document.request_status,

        "request_fingerprint":
            document.request_fingerprint,

    }


def save_commitment_change(document, values):

    allowed = {

        "promised_amount",

        "promised_date",

        "remaining_amount",

        "commitment_status",

        "last_checked",

    }

    if set(values) - allowed:

        frappe.throw("Invalid lifecycle update fields.")

    document.update(values)

    token = AUTHORIZED_CHANGE.set(
        (document, dict(values))
    )

    try:

        document.save(
            ignore_permissions=True
        )

    finally:

        AUTHORIZED_CHANGE.reset(token)


def is_authorized_change(document, field):

    context = AUTHORIZED_CHANGE.get()

    return bool(

        context

        and context[0] is document

        and field in context[1]

        and document.get(field) == context[1][field]

    )


def execute_commitment(
    document,
    action,
    changes,
):

    if action == "Cancel Commitment":

        values = {

            "commitment_status": "Cancelled",

            "last_checked": now_datetime(),

        }

    else:

        if action == "Reschedule Commitment":

            document.promised_date = getdate(
                changes["promised_date"]
            )

        elif action == "Revise Commitment":

            document.promised_amount = float(
                service.money(
                    changes["promised_amount"]
                )
            )

        calculated = allocation.financial_values(

            document,

            service.money(
                document.received_amount or 0
            ),

        )

        values = {

            "promised_date":
                document.promised_date,

            "promised_amount":
                document.promised_amount,

            "remaining_amount":
                calculated["remaining_amount"],

            "commitment_status":
                calculated["commitment_status"],

            "last_checked":
                calculated["last_checked"],

        }

    save_commitment_change(
        document,
        values,
    )

    if document.commitment_type == "Recurring Installment":

        parent = frappe.get_doc(
            AGREEMENT,
            document.recurring_agreement,
            for_update=True,
        )

        generation.reconcile(
            parent,
            lock=True,
        )

    return snapshot(document)


def execute_agreement(
    document,
    action,
    reason,
):

    targets = {

        "Suspend Agreement": "Suspended",

        "Resume Agreement": "Active",

        "Cancel Agreement": "Cancelled",

        "Expire Agreement": "Expired",

        "Complete Agreement": "Completed",

    }

    document.agreement_status = targets[action]

    document.status_reason = reason

    agreements.save_authorized(document)

    return snapshot(document)


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def review_request(
    request,
    decision,
    reason,
    expected_fingerprint,
    company=None,
):

    if decision not in (
        "Approve",
        "Reject",
        "Withdraw",
    ):

        frappe.throw("Invalid lifecycle decision.")

    reason = service.text(
        reason,
        "review reason",
        maximum=2000,
    )

    savepoint = "recovery_lifecycle_execution"

    frappe.db.savepoint(savepoint)

    try:

        settings = get_settings()

        initial = frappe.get_doc(DT, request)

        account, document = get_reference(

            initial.reference_doctype,

            initial.reference_name,

            settings,

            reviewer=(decision != "Withdraw"),

            lock=True,

        )

        record = frappe.get_doc(

            DT,

            request,

            for_update=True,

        )

        if (

            record.recovery_account != account.name

            or record.company != account.company

            or record.customer != account.customer

            or record.reference_name != document.name

            or record.reference_doctype != document.doctype

        ):

            frappe.throw(
                "Lifecycle request scope mismatch."
            )

        if record.request_status != "Pending Approval":

            frappe.throw(
                "Lifecycle request already processed."
            )

        calculated = agreements.fingerprint(
            request_payload(record)
        )

        if (

            not hmac.compare_digest(
                calculated,
                record.request_fingerprint,
            )

            or not hmac.compare_digest(
                calculated,
                str(expected_fingerprint or ""),
            )

        ):

            frappe.throw(
                "Lifecycle request fingerprint mismatch."
            )

        actor = frappe.session.user

        if decision == "Withdraw":

            if record.requested_by != actor:

                frappe.throw(
                    "Only requester can withdraw the request.",
                    frappe.PermissionError,
                )

        elif record.requested_by == actor:

            frappe.throw(
                "Requester cannot approve their own request.",
                frappe.PermissionError,
            )

        result = {}

        if decision == "Approve":

            prepared = prepare(

                record.reference_doctype,

                record.reference_name,

                record.requested_action,

                json.loads(record.proposed_changes),

                reviewer=True,

                lock=True,

            )

            if not hmac.compare_digest(

                prepared["reference_fingerprint"],

                record.reference_fingerprint,

            ):

                frappe.throw(
                    "Reference changed after request creation. "
                    "Reject and submit a new request."
                )

            document = prepared["document"]

            if document.doctype == COMMITMENT:

                result = execute_commitment(

                    document,

                    record.requested_action,

                    prepared["changes"],

                )

            elif record.requested_action == "Revise Agreement Schedule":

                from payment_recovery.commitments.schedule_revision import (
                    execute_revision,
                )

                record.review_reason = reason

                result = execute_revision(
                    prepared["account"],
                    document,
                    prepared["changes"],
                    settings,
                    record,
                )

            else:

                result = execute_agreement(

                    document,

                    record.requested_action,

                    reason,

                )

        record.request_status = {

            "Approve": "Applied",

            "Reject": "Rejected",

            "Withdraw": "Withdrawn",

        }[decision]

        record.reviewed_by = actor

        record.reviewed_on = now_datetime()

        record.review_reason = reason

        record.execution_result = agreements.canonical(
            result
        )

        save_request(record)

        return {

            "status": record.request_status,

            "request": record.name,

            "result": result,

        }

    except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
        # InnoDB may destroy savepoints; preserve the conflict for the owner.
        raise

    except Exception:

        frappe.db.rollback(
            save_point=savepoint
        )

        raise
