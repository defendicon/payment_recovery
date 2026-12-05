from payment_recovery.forecasting.transactions import retry_job_transaction
from payment_recovery.configuration.jobs import bound_company_job
import hashlib

from payment_recovery.configuration.scope import company_endpoint
import frappe

from frappe.utils import (
    today,
    getdate,
    now_datetime,
    cint,
)

from payment_recovery.commitments import (
    service,
    agreements,
)

from payment_recovery.recovery import get_settings


DT = "Customer Payment Commitment"

PARENT = "Recurring Payment Agreement"

MAX_BATCH = 100


def installment_key(agreement, number):

    value = (
        f"payment-recovery:installment:"
        f"{agreement}:{number}"
    )

    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def validate_feature(settings):

    agreements.validate_feature(settings)

    if not settings.enable_installment_generation:

        frappe.throw("Installment generation is disabled.")


def existing_installments(parent, lock=False):

    query = """
        SELECT *
        FROM `tabCustomer Payment Commitment`
        WHERE recurring_agreement = %s
        ORDER BY installment_number, name
    """

    if lock:

        query += " FOR UPDATE"

    return frappe.db.sql(

        query,

        (parent.name,),

        as_dict=True,

    )


def reconcile(parent, lock=False, *, children=None):

    snapshot = agreements.verify_snapshot(parent)

    planned = snapshot["schedule"]["installments"]

    # Reports supply a complete, native-authorized bounded child set in one read.
    # Mutating callers keep the existing locking lookup and transaction behavior.
    if children is None:
        children = existing_installments(parent, lock=lock)
    elif lock:
        frappe.throw("Preloaded installments cannot replace a locking read.")
    else:
        children = sorted(children, key=lambda row: (int(row.installment_number), row.name))

    if len(children) > len(planned):

        frappe.throw("Installment history exceeds schedule.")

    principal = service.ZERO

    unpaid = service.ZERO

    cancelled_count = 0

    cancelled_unpaid = service.ZERO

    for index, child in enumerate(children):

        expected = planned[index]

        number = index + 1

        if (

            cint(child.installment_number) != number

            or child.installment_key
                != installment_key(parent.name, number)

            or child.company != parent.company

            or child.customer != parent.customer

            or child.recovery_account
                != parent.recovery_account

            or child.commitment_currency != parent.currency

            or child.commitment_type
                != "Recurring Installment"

            or child.purpose_code != parent.purpose_code

            or (child.purpose_invoice or "")
                != (parent.purpose_invoice or "")

            or str(child.scheduled_due_date)
                != expected["due_date"]

            or service.money(child.promised_amount)
                != service.money(expected["expected_amount"])

        ):

            frappe.throw(
                "Recurring installment history requires review."
            )

        promised = service.money(
            child.promised_amount,
            positive=True,
        )

        received = service.money(
            child.received_amount or 0
        )

        remaining = service.money(
            child.remaining_amount or 0
        )

        if promised != received + remaining:

            frappe.throw("Installment balance mismatch.")

        if child.commitment_status == "Completed":

            if remaining != service.ZERO:

                frappe.throw(
                    "Completed installment has unpaid balance."
                )

        elif child.commitment_status in service.ACTIVE_STATUSES:

            if remaining <= service.ZERO:

                frappe.throw(
                    "Active installment has invalid balance."
                )

        elif child.commitment_status == "Cancelled":

            cancelled_count += 1

            cancelled_unpaid += remaining

        else:

            frappe.throw(
                "Installment lifecycle requires reconciliation."
            )

        principal += promised

        if child.commitment_status != "Cancelled":

            unpaid += remaining

    if cint(parent.generated_installments) != len(children):

        frappe.throw("Generated installment count mismatch.")

    if children:

        if str(parent.last_generated_due_date) != str(
            children[-1].scheduled_due_date
        ):

            frappe.throw("Last generated date mismatch.")

    parent_reserved = service.ZERO

    if parent.agreement_model == "Fixed Outstanding":

        target = service.money(
            parent.agreement_amount,
            positive=True,
        )

        if principal > target:

            frappe.throw("Generated principal exceeds agreement.")

        parent_reserved = target - principal

    elif parent.agreement_model != "Running Business":

        frappe.throw("Unknown agreement model.")

    return {

        "snapshot": snapshot,

        "children": children,

        "generated_count": len(children),

        "generated_principal": principal,

        "generated_unpaid": unpaid,

        "cancelled_count": cancelled_count,

        "cancelled_unpaid": cancelled_unpaid,

        "parent_reserved": parent_reserved,

    }


def authorize_parent(name, lock=False):

    settings = get_settings()

    validate_feature(settings)

    initial = frappe.get_doc(PARENT, name)

    from payment_recovery.commitments import advance

    account = service.authorize_account(
        initial.recovery_account,
        settings,
        lock=lock,
        allow_settled=(
            advance.enabled(settings)
        ),
    )

    parent = frappe.get_doc(

        PARENT,

        name,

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

    if parent.agreement_status != "Active":

        frappe.throw("Agreement is not active.")

    if (

        not parent.requested_by

        or not parent.decision_by

        or not parent.decision_on

        or not parent.activated_by

        or not parent.activated_on

        or parent.requested_by == parent.decision_by

        or parent.requested_by == parent.activated_by

    ):

        frappe.throw("Agreement approval history is invalid.")

    if agreements.get_currency(account, settings) != parent.currency:

        frappe.throw("Agreement currency mismatch.")

    return settings, account, parent


def validate_batch(value):

    result = cint(value)

    if (

        isinstance(value, bool)

        or str(value) != str(result)

        or not 1 <= result <= MAX_BATCH

    ):

        frappe.throw("Batch size must be between 1 and 100.")

    return result


def prepare(name, limit=25, lock=False):

    limit = validate_batch(limit)

    settings, account, parent = authorize_parent(

        name,

        lock=lock,

    )

    history = reconcile(parent, lock=lock)

    schedule_rows = history["snapshot"]["schedule"][
        "installments"
    ]

    due = [

        row

        for row in schedule_rows[history["generated_count"]:]

        if getdate(row["due_date"]) <= getdate(today())

    ][:limit]

    commitments = service.get_active_commitments(

        account,

        lock=lock,

    )

    reserved = agreements.reserved_agreements(

        account,

        lock=lock,

    )

    financial_rows = (

        commitments

        + agreements.reservation_rows(reserved)

    )

    from payment_recovery.commitments import advance

    existing_reserved = sum(
        (
            service.money(row.remaining_amount)
            for row in financial_rows
        ),
        service.ZERO,
    )

    funds = advance.get_funds(
        account,
        parent,
        settings,
        lock=lock,
    )

    invoice_capacity = None

    if parent.purpose_invoice:

        invoice_capacity = service.validate_invoice(

            account,

            settings,

            parent.currency,

            {

                "purpose_invoice": parent.purpose_invoice,

                "purpose_code": parent.purpose_code,

                "promised_amount": service.ZERO,

            },

            financial_rows,

            lock,

        )

    advance_plan = {}
    advance_used = service.ZERO
    available_advance = service.ZERO

    deferred = []

    if funds:

        if history["generated_unpaid"] > service.ZERO:

            frappe.throw(
                "Allocate confirmed advances to existing unpaid "
                "installments before generating additional installments."
            )

        balance = advance.eligible_balance(
            account,
            settings, lock=lock,
        )

        planning_balance = advance.invoice_plan_balance(
            balance, existing_reserved, history["parent_reserved"], invoice_capacity,
        )

        planned = advance.build_plan(
            parent,
            due,
            funds,
            planning_balance,
            existing_reserved,
            history["parent_reserved"],
            settings,
        )

        due = planned["selected"]
        deferred = planned["deferred"]
        advance_plan = planned["allocations"]
        advance_used = planned["advance_used"]
        available_advance = planned["initial_advance"]

        projected = planned["projected_reserved"]

        capacity = {
            "outstanding": float(balance),
            "reserved": float(existing_reserved),
            "available": float(
                max(service.ZERO, balance - existing_reserved)
            ),
            "requested": float(
                max(service.ZERO, projected - existing_reserved)
            ),
            "available_after": float(
                max(service.ZERO, balance - projected)
            ),
            "active_commitments": len(financial_rows),
            "projected_reserved": float(projected),
            "confirmed_advance": float(available_advance),
            "advance_used": float(advance_used),
        }

    else:

        if account.recovery_status != "Active":

            frappe.throw(
                "Settled account requires confirmed advance funds."
            )

        balance = service.live_outstanding(
            account,
            settings, lock=lock,
        )

        if existing_reserved > balance:

            frappe.throw(
                "Existing reservations exceed live outstanding. "
                "Financial review is required."
            )

        if parent.agreement_model == "Running Business":

            available = balance - existing_reserved

            affordable = []

            for index, row in enumerate(due):

                amount = service.money(
                    row["expected_amount"],
                    positive=True,
                )

                if amount > available:

                    deferred = due[index:]

                    break

                affordable.append(row)

                available -= amount

            due = affordable

        additional = sum(
            (
                service.money(
                    row["expected_amount"],
                    positive=True,
                )
                for row in due
            ),
            service.ZERO,
        )

        if parent.agreement_model == "Fixed Outstanding":

            if additional > history["parent_reserved"]:

                frappe.throw(
                    "Generation exceeds remaining parent reservation."
                )

            additional = service.ZERO

        capacity = service.calculate_capacity(
            balance,
            financial_rows,
            additional,
        )

    if invoice_capacity is not None:
        projected_invoice = service.money(invoice_capacity["reserved"]) - advance_used
        invoice_outstanding = service.money(invoice_capacity["outstanding"])
        if projected_invoice < service.ZERO:
            frappe.throw("Invalid projected invoice reservation.")
        if not funds and projected_invoice > invoice_outstanding:
            frappe.throw("Invoice reservations exceed invoice outstanding.")
        invoice_capacity["projected_reserved"] = float(projected_invoice)
        invoice_capacity["confirmed_advance"] = float(available_advance)
        invoice_capacity["advance_used"] = float(advance_used)
        invoice_capacity["available_after"] = float(max(service.ZERO, invoice_outstanding - projected_invoice))

    return {

        "account": account,

        "parent": parent,

        "history": history,

        "due": due,

        "deferred": deferred,

        "advance_plan": advance_plan,

        "advance_used": advance_used,

        "available_advance": available_advance,

        "capacity": capacity,

        "invoice_capacity": invoice_capacity,

    }


def preview_result(prepared):

    history = prepared["history"]

    return {

        "agreement": prepared["parent"].name,

        "already_generated": history["generated_count"],

        "due_installments": prepared["due"],

        "confirmed_advance": float(
            prepared["available_advance"]
        ),

        "advance_to_allocate": float(
            prepared["advance_used"]
        ),

        "deferred_installments": prepared["deferred"],

        "parent_reserved": float(
            history["parent_reserved"]
        ),

        "customer_capacity": prepared["capacity"],

        "invoice_capacity": prepared["invoice_capacity"],

    }


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def preview_generation(agreement, limit=25, company=None):

    return {

        "status": "VALIDATED",

        **preview_result(
            prepare(agreement, limit)
        ),

    }


def generate(agreement, limit=25, source="Manual"):

    if source not in ("Manual", "Scheduler"):

        frappe.throw("Invalid generation source.")

    savepoint = "recurring_installment_generation"

    frappe.db.savepoint(savepoint)

    try:

        prepared = prepare(

            agreement,

            limit,

            lock=True,

        )

        account = prepared["account"]

        parent = prepared["parent"]

        history = prepared["history"]

        from payment_recovery.commitments import advance

        created = []

        advance_allocations = []

        generated_pairs = []

        for row in prepared["due"]:

            number = row["installment_number"]

            due = getdate(row["due_date"])

            amount = float(
                service.money(
                    row["expected_amount"],
                    positive=True,
                )
            )

            key = installment_key(
                parent.name,
                number,
            )

            if frappe.db.exists(
                DT,
                {"installment_key": key},
            ):

                frappe.throw(
                    "Installment identity already exists."
                )

            doc = frappe.get_doc({

                "doctype": DT,

                "recovery_account": account.name,

                "company": account.company,

                "customer": account.customer,

                "assigned_user": (
                    account.assigned_user
                    or frappe.session.user
                ),

                "commitment_type":
                    "Recurring Installment",

                "commitment_title":
                    f"Installment {number} - {parent.agreement_title}"[:140],

                "commitment_currency":
                    parent.currency,

                "purpose_code":
                    parent.purpose_code,

                "purpose_invoice":
                    parent.purpose_invoice,

                "purpose_description":
                    parent.purpose_description,

                "recurring_agreement":
                    parent.name,

                "installment_number": number,

                "installment_key": key,

                "scheduled_due_date": due,

                "commitment_datetime":
                    now_datetime(),

                "commitment_date":
                    today(),

                "promised_date": due,

                "promised_amount": amount,

                "received_amount": 0,

                "remaining_amount": amount,

                "commitment_status": (

                    "Broken Promise"

                    if due < getdate(today())

                    else "Due Today"

                ),

                "generation_source": source,

                "generated_by":
                    frappe.session.user,

                "generated_on":
                    now_datetime(),

                "is_catch_up_installment": int(
                    due < getdate(today())
                ),

                "remarks":
                    "Generated from recurring payment agreement.",

            })

            service.insert_authorized(doc)

            created.append(doc.name)

            generated_pairs.append((
                number,
                doc.name,
            ))

        if created:

            parent.generated_installments = (

                history["generated_count"]

                + len(created)

            )

            parent.last_generated_on = now_datetime()

            parent.last_generated_due_date = (

                prepared["due"][-1]["due_date"]

            )

            agreements.save_authorized(parent)

        for number, commitment in generated_pairs:

            plan = prepared["advance_plan"].get(
                number,
                [],
            )

            if plan:

                advance_allocations.extend(
                    advance.apply_plan(
                        commitment,
                        plan,
                    )
                )

        verified = reconcile(parent, lock=True)

        if prepared["advance_used"]:

            settings = get_settings()

            actual_rows = (
                service.get_active_commitments(account, lock=True)
                + agreements.reservation_rows(
                    agreements.reserved_agreements(account, lock=True)
                )
            )
            actual_reserved = sum(
                (service.money(row.remaining_amount) for row in actual_rows),
                service.ZERO,
            )
            if parent.purpose_invoice:
                actual_invoice = sum(
                    (service.money(row.remaining_amount) for row in actual_rows
                     if row.purpose_invoice == parent.purpose_invoice),
                    service.ZERO,
                )
                expected_invoice = service.money(
                    prepared["invoice_capacity"]["projected_reserved"]
                )
                if actual_invoice != expected_invoice:
                    frappe.throw("Advance-backed invoice reservation reconciliation failed.")

            expected_reserved = service.money(
                prepared["capacity"]["projected_reserved"]
            )

            if actual_reserved != expected_reserved:

                frappe.throw(
                    "Advance-backed reservation reconciliation failed."
                )


        return {

            "status": "SUCCESS",

            "agreement": parent.name,

            "created": created,

            "created_count": len(created),

            "advance_allocations": advance_allocations,

            "advance_used": float(
                prepared["advance_used"]
            ),

            "deferred_count": len(prepared["deferred"]),

            "deferred_installments": prepared["deferred"],

            "generated_total":
                verified["generated_count"],

            "parent_reserved":
                float(verified["parent_reserved"]),

            "generated_unpaid":
                float(verified["generated_unpaid"]),

        }

    except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
        # InnoDB may destroy savepoints; preserve the conflict for the owner.
        raise

    except Exception:

        frappe.db.rollback(save_point=savepoint)

        raise


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def generate_installments(agreement, limit=25, company=None):

    return generate(

        agreement,

        limit,

        source="Manual",

    )


def scheduler_identity(settings):

    user = settings.installment_scheduler_user

    if (

        not user

        or user in ("Administrator", "Guest")

        or not frappe.db.get_value("User", user, "enabled")

        or frappe.db.get_value("User", user, "user_type")
            != "System User"

    ):

        frappe.throw("Configure an eligible scheduler user.")

    return user


@retry_job_transaction
@bound_company_job('Recurring Payment Agreement', 'agreement')
def generate_for_scheduler(agreement, company=None):

    settings = get_settings()

    if not settings.enable_installment_scheduler:

        return {"status": "DISABLED"}

    validate_feature(settings)

    actor = scheduler_identity(settings)

    original_user = frappe.session.user

    try:

        frappe.set_user(actor)

        from payment_recovery.security.policies import require

        require("manage_automation")

        return generate(

            agreement,

            25,

            source="Scheduler",

        )

    finally:

        frappe.set_user(original_user)


def scheduled_installment_cycle():

    settings = get_settings()

    if not settings.enable_installment_scheduler:

        return

    validate_feature(settings)

    scheduler_identity(settings)

    names = frappe.get_all(

        PARENT,

        filters={

            "company": settings.company,

            "agreement_status": "Active",

            "start_date": ["<=", today()],

        },

        pluck="name",

        order_by="name asc",

    )

    for name in names:

        frappe.enqueue(

            "payment_recovery.commitments.generation."
            "generate_for_scheduler",

            queue="default",

            agreement=name,
            company=settings.company,

            job_id=f"payment-recovery-installment-{name}",

            deduplicate=True,

            enqueue_after_commit=True,

        )
