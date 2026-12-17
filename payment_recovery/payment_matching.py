import frappe
from frappe.utils import flt, getdate, today, now_datetime

from payment_recovery.recovery import get_settings

COMMITMENT = "Customer Payment Commitment"
ALLOCATION = "Recovery Payment Allocation"
ACCOUNT = "Customer Recovery Account"

ACTIVE_STATUSES = (
    "Upcoming",
    "Due Today",
    "Partially Paid",
    "Broken Promise",
    "Partially Paid - Overdue",
)

MATCHABLE_STATUSES = ACTIVE_STATUSES + ("Completed",)


def calculate_status(promised, received, due, current=None):

    promised = flt(promised, 2)
    received = flt(received, 2)

    due = getdate(due)
    current = getdate(current or today())

    remaining = max(
        0, flt(promised - received, 2)
    )

    if remaining <= 0.01:
        status = "Completed"

    elif current > due:
        status = (
            "Partially Paid - Overdue"
            if received > 0
            else "Broken Promise"
        )

    elif received > 0:
        status = "Partially Paid"

    elif current == due:
        status = "Due Today"

    else:
        status = "Upcoming"

    return {
        "received_amount": received,
        "remaining_amount": remaining,
        "commitment_status": status,
    }


def get_payment(name):

    return frappe.db.get_value(
        "Payment Entry",
        name,
        [
            "name",
            "company",
            "party_type",
            "party",
            "payment_type",
            "posting_date",
            "creation",
            "paid_from",
            "base_received_amount",
            "paid_from_account_currency",
            "paid_to_account_currency",
            "docstatus",
            "is_opening",
        ],
        as_dict=True,
    )


def valid_payment(payment, commitment, settings):

    if not payment:
        return False

    return bool(
        payment.docstatus == 1
        and payment.company == commitment.company
        and payment.party_type == "Customer"
        and payment.party == commitment.customer
        and payment.payment_type == "Receive"
        and payment.is_opening == "No"
        and payment.paid_from == settings.receivable_account
        and flt(payment.base_received_amount) > 0
        and getdate(payment.posting_date) >=
            getdate(commitment.commitment_date)
        and getdate(payment.posting_date) <= getdate(today())
    )


def get_candidate_payments(commitment, settings):

    return frappe.get_all(
        "Payment Entry",
        filters={
            "company": commitment.company,
            "party_type": "Customer",
            "party": commitment.customer,
            "payment_type": "Receive",
            "docstatus": 1,
            "is_opening": "No",
            "paid_from": settings.receivable_account,
            "posting_date": [
                "between",
                [
                    commitment.commitment_date,
                    today(),
                ],
            ],
        },
        fields=[
            "name",
            "posting_date",
            "creation",
        ],
        order_by="posting_date asc, creation asc",
        limit_page_length=0,
    )


def process_commitment(name, settings, dry_run=True):

    from payment_recovery.commitments.service import (
        check_legacy_matching,
    )

    check_legacy_matching(settings)


    commitment = frappe.get_doc(COMMITMENT, name)

    if commitment.company != settings.company:
        frappe.throw("Invalid commitment company.")

    if commitment.commitment_status not in MATCHABLE_STATUSES:
        return {
            "commitment": name,
            "skipped": True,
        }

    if (
        flt(commitment.promised_amount) <= 0
        or not commitment.commitment_date
        or not commitment.promised_date
    ):
        frappe.throw("Invalid commitment data.")

    account = frappe.get_doc(
        ACCOUNT, commitment.recovery_account
    )

    if (
        account.company != commitment.company
        or account.customer != commitment.customer
    ):
        frappe.throw("Recovery account mismatch.")

    currency = frappe.db.get_value(
        "Company",
        commitment.company,
        "default_currency",
    )

    allocations = frappe.get_all(
        ALLOCATION,
        filters={"commitment": name},
        fields=[
            "name",
            "payment_entry",
            "allocated_amount",
            "allocation_status",
        ],
        limit_page_length=0,
    )

    received = 0
    actions = []
    review = []

    for row in allocations:

        if row.allocation_status != "Active":
            continue

        payment = get_payment(row.payment_entry)

        if not valid_payment(
            payment, commitment, settings
        ):

            actions.append({
                "action": "REVERSE",
                "payment": row.payment_entry,
                "amount": flt(row.allocated_amount),
            })

            if not dry_run:

                allocation = frappe.get_doc(
                    ALLOCATION, row.name
                )

                allocation.allocation_status = "Reversed"
                allocation.remarks = (
                    "Payment cancelled or no longer eligible."
                )

                allocation.save(
                    ignore_permissions=True
                )

        else:

            allocated = flt(row.allocated_amount, 2)

            if (
                allocated <= 0
                or allocated >
                    flt(payment.base_received_amount, 2)
            ):
                frappe.throw(
                    "Invalid existing payment allocation."
                )

            received += allocated

    promised = flt(commitment.promised_amount, 2)

    if received > promised + 0.01:
        frappe.throw("Existing allocations exceed commitment.")

    remaining = max(
        0, flt(promised - received, 2)
    )

    other_commitments = frappe.get_all(
        COMMITMENT,
        filters={
            "recovery_account":
                commitment.recovery_account,
            "name": ["!=", commitment.name],
            "commitment_status": [
                "in", ACTIVE_STATUSES
            ],
        },
        pluck="name",
        limit_page_length=0,
    )

    if other_commitments and remaining > 0.01:

        review.append({
            "reason": "Multiple open commitments require review",
            "commitments": other_commitments,
        })

    elif (
        remaining > 0.01
        and account.recovery_status in ("Active", "Settled")
    ):

        candidates = get_candidate_payments(
            commitment, settings
        )

        for candidate in candidates:

            if remaining <= 0.01:
                break

            if frappe.db.exists(
                ALLOCATION,
                {"payment_entry": candidate.name},
            ):
                continue

            payment = get_payment(candidate.name)

            if not valid_payment(
                payment, commitment, settings
            ):
                continue

            if (
                payment.paid_from_account_currency != currency
                or payment.paid_to_account_currency != currency
            ):

                review.append({
                    "payment": payment.name,
                    "reason": "Currency requires manual review",
                })

                continue

            if (
                getdate(payment.posting_date)
                == getdate(commitment.commitment_date)
            ):

                review.append({
                    "payment": payment.name,
                    "reason": "Same-day payment requires review",
                })

                continue

            amount = min(
                remaining,
                flt(payment.base_received_amount, 2),
            )

            amount = flt(amount, 2)

            if amount <= 0:
                continue

            if not dry_run:

                allocation = frappe.get_doc({
                    "doctype": ALLOCATION,
                    "commitment": commitment.name,
                    "payment_entry": payment.name,
                    "company": commitment.company,
                    "customer": commitment.customer,
                    "posting_date": payment.posting_date,
                    "allocated_amount": amount,
                    "allocation_status": "Active",
                    "allocated_on": now_datetime(),
                    "remarks": "Recovery payment matching",
                })

                allocation.insert(
                    ignore_permissions=True
                )

            received = flt(received + amount, 2)

            remaining = max(
                0, flt(promised - received, 2)
            )

            actions.append({
                "action": "ALLOCATE",
                "payment": payment.name,
                "amount": amount,
            })

    values = calculate_status(
        promised,
        received,
        commitment.promised_date,
    )

    if not dry_run:

        from payment_recovery.commitments.service import save_financial_update
        save_financial_update(commitment, {**values, "last_checked": now_datetime()})

    return {
        "commitment": commitment.name,
        "customer": commitment.customer,
        "promised_amount": promised,
        **values,
        "actions": actions,
        "review": review,
    }


def sync_commitments(dry_run=True):

    if type(dry_run) is not bool:
        frappe.throw("dry_run must be boolean.")

    settings = get_settings()

    if not dry_run:

        # Serialize recovery account changes.
        # Locks remain until caller commits or rolls back.

        frappe.db.sql("""
            SELECT name
            FROM `tabCustomer Recovery Account`
            WHERE company = %s
            ORDER BY name
            FOR UPDATE
        """, (settings.company,))

    commitments = frappe.get_all(
        COMMITMENT,
        filters={
            "company": settings.company,
            "commitment_status": [
                "in", MATCHABLE_STATUSES
            ],
        },
        pluck="name",
        order_by="commitment_date asc, creation asc",
        limit_page_length=0,
    )

    results = []

    for name in commitments:

        results.append(
            process_commitment(
                name,
                settings,
                dry_run=dry_run,
            )
        )

    return {
        "mode": "DRY RUN" if dry_run else "APPLY",
        "commitments_checked": len(results),
        "allocations": sum(
            1
            for row in results
            for action in row.get("actions", [])
            if action["action"] == "ALLOCATE"
        ),
        "reversals": sum(
            1
            for row in results
            for action in row.get("actions", [])
            if action["action"] == "REVERSE"
        ),
        "review_required": sum(
            len(row.get("review", []))
            for row in results
        ),
        "details": results,
    }
