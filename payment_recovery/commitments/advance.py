import hashlib

import frappe

from frappe.utils import getdate, today

from payment_recovery.commitments import (
    service,
    allocation,
    instructions,
    agreements,
)


def enabled(settings):

    return bool(
        settings.enable_purpose_matching
        and settings.enable_payment_instructions
        and settings.enable_advance_allocation
    )


def eligible_balance(account, settings, lock=False):

    customer = frappe.get_doc(
        "Customer",
        account.customer,
    )

    customer.check_permission("read")

    if customer.disabled:

        frappe.throw("Customer is disabled.")

    from payment_recovery.recovery import (
        get_customer_balance,
        get_exclusion_reason,
    )

    if get_exclusion_reason(
        frappe._dict(
            customer=customer.name,
            is_internal_customer=customer.is_internal_customer,
        ),
        settings,
    ):

        frappe.throw("Customer is excluded from recovery.")

    row = get_customer_balance(
        settings,
        account.customer,
        lock=lock,
    )

    value = row.outstanding if row else 0

    balance = service.money(
        max(0, value or 0)
    )

    if balance < service.money(
        settings.minimum_balance or 0
    ):

        return service.ZERO

    return balance


def get_funds(account, parent, settings, lock=False):

    if not enabled(settings):

        return []

    # Advance-backed generation includes financial
    # allocation, so allocation permissions are required.

    query = """
        SELECT *
        FROM `tabRecovery Payment Instruction`
        WHERE recovery_account = %s
          AND recurring_agreement = %s
          AND instruction_status = 'Active'
        ORDER BY confirmed_on, name
    """

    if lock:

        query += " FOR UPDATE"

    rows = frappe.db.sql(
        query,
        (account.name, parent.name),
        as_dict=True,
    )

    if not rows:

        return []

    allocation.authorize_account(
        account.name,
        settings,
        lock=lock,
    )

    funds = []

    for instruction in rows:

        payment_account, payment = (
            allocation.get_payment_context(
                instruction.payment_entry,
                settings,
                lock=lock,
            )
        )

        if (
            payment_account.name != account.name
            or instruction.company != account.company
            or instruction.customer != account.customer
            or instruction.purpose_code != parent.purpose_code
            or instruction.target_commitment
        ):

            frappe.throw(
                "Advance instruction scope mismatch."
            )

        capacity = allocation.payment_capacity(
            payment,
            settings,
        )

        invoice = instructions.validate_target(
            account,
            payment,
            instruction.purpose_code,
            parent.name,
            lock=lock,
        )

        history_query = """
            SELECT name, allocation_status
            FROM `tabRecovery Payment Allocation`
            WHERE payment_entry = %s
        """

        if lock:

            history_query += " FOR UPDATE"

        history = frappe.db.sql(
            history_query,
            (payment.name,),
            as_dict=True,
        )

        if any(
            row.allocation_status == "Reversed"
            for row in history
        ):

            frappe.throw(
                "Advance payment has reversal history."
            )

        confirmed = service.money(
            instruction.confirmed_amount,
            positive=True,
        )

        if confirmed > instructions.confirmed_limit(capacity, invoice):

            frappe.throw(
                "Advance instruction exceeds actual payment."
            )

        used = service.ZERO

        targets = set()

        existing = allocation.active_allocations(
            payment_entry=payment.name,
            lock=lock,
        )

        for row in existing:

            target = allocation.get_commitment(
                row.commitment,
                account,
                lock=lock,
            )

            if (
                row.company != account.company
                or row.customer != account.customer
                or target.recurring_agreement != parent.name
                or allocation.effective_purpose(target)
                    != parent.purpose_code
                or (row.reference_invoice or None) != invoice
                or (target.purpose_invoice or None) != invoice
            ):

                frappe.throw(
                    "Advance payment allocation requires review."
                )

            allocation.validate_previous_payment_history(
                target,
                settings,
                lock=lock,
            )

            targets.add(target.name)

            used += service.money(
                row.allocated_amount,
                positive=True,
            )

        remaining = confirmed - used

        if remaining < service.ZERO:

            frappe.throw(
                "Advance allocation exceeds confirmed amount."
            )

        if remaining == service.ZERO:

            continue

        if targets and not settings.enable_split_allocation:

            continue

        funds.append({
            "instruction": instruction.name,
            "payment_entry": payment.name,
            "posting_date": getdate(payment.posting_date),
            "remaining": remaining,
            "reason": instruction.confirmation_reason,
        })

    funds.sort(
        key=lambda row: (
            row["posting_date"],
            row["instruction"],
        )
    )

    return funds


def invoice_plan_balance(balance, existing_reserved, parent_reserved, invoice_capacity):
    if invoice_capacity is None:
        return balance

    invoice_reserved = service.money(invoice_capacity["reserved"])
    invoice_outstanding = service.money(invoice_capacity["outstanding"])
    unrelated_invoice = invoice_reserved - parent_reserved
    if unrelated_invoice < service.ZERO or invoice_reserved > existing_reserved:
        frappe.throw("Invalid invoice reservation reconciliation.")
    if unrelated_invoice > invoice_outstanding:
        frappe.throw("Unrelated invoice reservations exceed invoice outstanding.")

    return min(balance, existing_reserved - invoice_reserved + invoice_outstanding)


def build_plan(
    parent,
    due,
    funds,
    balance,
    existing_reserved,
    parent_reserved,
    settings,
):

    funds = [
        dict(row)
        for row in funds
    ]

    initial_funds = sum(
        (
            row["remaining"]
            for row in funds
        ),
        service.ZERO,
    )

    fixed = (
        parent.agreement_model == "Fixed Outstanding"
    )

    other_reserved = (
        existing_reserved - parent_reserved
        if fixed
        else existing_reserved
    )

    if other_reserved < service.ZERO:

        frappe.throw("Invalid reservation reconciliation.")

    if other_reserved > balance:

        frappe.throw(
            "Unrelated reservations exceed outstanding. "
            "Financial review required."
        )

    if fixed and (
        parent_reserved >
        balance - other_reserved + initial_funds
    ):

        frappe.throw(
            "Fixed agreement is not covered by outstanding "
            "and confirmed advance funds."
        )

    reserved = existing_reserved

    selected = []

    deferred = []

    allocations = {}

    consumed = service.ZERO

    for index, row in enumerate(due):

        amount = service.money(
            row["expected_amount"],
            positive=True,
        )

        remaining = amount

        plan = []

        tentative = [
            dict(fund)
            for fund in funds
        ]

        for fund in tentative:

            if remaining <= service.ZERO:

                break

            if fund["remaining"] <= service.ZERO:

                continue

            paid = min(
                remaining,
                fund["remaining"],
            )

            plan.append({
                "instruction": fund["instruction"],
                "payment_entry": fund["payment_entry"],
                "reason": fund["reason"],
                "amount": paid,
            })

            remaining -= paid

            fund["remaining"] -= paid

            if not settings.enable_split_allocation:

                fund["remaining"] = service.ZERO

        covered = amount - remaining

        projected = (
            reserved - covered
            if fixed
            else reserved + remaining
        )

        if fixed:

            if amount > parent_reserved - sum(
                (
                    service.money(r["expected_amount"])
                    for r in selected
                ),
                service.ZERO,
            ):

                frappe.throw(
                    "Installment exceeds fixed agreement principal."
                )

            remaining_funds = sum(
                (
                    f["remaining"]
                    for f in tentative
                ),
                service.ZERO,
            )

            future_principal = (
                parent_reserved
                - sum(
                    (
                        service.money(r["expected_amount"])
                        for r in selected
                    ),
                    service.ZERO,
                )
                - amount
            )

            shortfall = max(
                service.ZERO,
                projected - balance,
            )

            if shortfall > min(
                future_principal,
                remaining_funds,
            ):

                deferred = due[index:]

                break

        elif projected > balance:

            deferred = due[index:]

            break

        selected.append(row)

        allocations[row["installment_number"]] = plan

        funds = tentative

        reserved = projected

        consumed += covered

    return {
        "selected": selected,
        "deferred": deferred,
        "allocations": allocations,
        "advance_used": consumed,
        "initial_advance": initial_funds,
        "projected_reserved": reserved,
    }


def apply_plan(commitment, plan):

    results = []

    for row in plan:

        request_id = hashlib.sha256(
            (
                "recurring-advance:"
                + row["instruction"]
                + ":"
                + commitment
            ).encode("utf-8")
        ).hexdigest()

        token = allocation.INSTRUCTION_CONTEXT.set(
            row["instruction"]
        )

        try:

            result = allocation.apply(
                row["payment_entry"],
                [{
                    "commitment": commitment,
                    "amount": float(row["amount"]),
                }],
                row["reason"],
                request_id,
                source="Manual",
            )

        finally:

            allocation.INSTRUCTION_CONTEXT.reset(token)

        results.extend(result["created"])

    return results
