from contextvars import ContextVar
from decimal import Decimal, InvalidOperation

import frappe

from payment_recovery.followup import ACTIVE_STATUSES


DT = "Customer Payment Commitment"
ACCOUNT = "Customer Recovery Account"

AUTHORIZED_INSERT = ContextVar(
    "commitment_authorized_insert",
    default=None,
)

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def money(value, positive=False):

    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        frappe.throw("Invalid monetary amount.")

    if (
        not amount.is_finite()
        or amount < ZERO
        or amount > Decimal("100000000000")
        or amount != amount.quantize(CENT)
        or (positive and amount <= ZERO)
    ):
        frappe.throw("Invalid monetary amount.")

    return amount.quantize(CENT)


def get_active_commitments(account, lock=False):

    query = """
        SELECT name, recovery_account, company, customer,
               promised_amount, received_amount,
               remaining_amount, promised_date,
               commitment_status
        FROM `tabCustomer Payment Commitment`
        WHERE company = %s
          AND customer = %s
          AND commitment_status IN %s
        ORDER BY name
    """

    if lock:
        query += " FOR UPDATE"

    rows = frappe.db.sql(
        query,
        (
            account.company,
            account.customer,
            tuple(ACTIVE_STATUSES),
        ),
        as_dict=True,
    )

    for row in rows:

        if row.recovery_account != account.name:
            frappe.throw(
                "Multiple recovery accounts require review."
            )

        promised = money(row.promised_amount, positive=True)
        received = money(row.received_amount or 0)
        remaining = money(row.remaining_amount or 0)

        if remaining != promised - received or remaining <= ZERO:
            frappe.throw(
                "Existing commitment balance requires review."
            )

    return rows


def insert_authorized(doc):

    token = AUTHORIZED_INSERT.set(doc)

    try:
        doc.insert(ignore_permissions=True)
    finally:
        AUTHORIZED_INSERT.reset(token)


AUTHORIZED_FINANCIAL_UPDATE = ContextVar(
    "commitment_authorized_financial_update",
    default=None,
)


def save_financial_update(doc, values):

    allowed = {
        "received_amount",
        "remaining_amount",
        "commitment_status",
        "last_checked",
    }

    if set(values) - allowed:
        frappe.throw("Invalid financial update.")

    doc.update(values)

    token = AUTHORIZED_FINANCIAL_UPDATE.set(
        (doc, dict(values))
    )

    try:
        doc.save(ignore_permissions=True)
    finally:
        AUTHORIZED_FINANCIAL_UPDATE.reset(token)


def validate_document(doc):

    if doc.is_new():

        if AUTHORIZED_INSERT.get() is not doc:
            frappe.throw(
                "Use the authorized commitment service.",
                frappe.PermissionError,
            )

        return

    before = doc.get_doc_before_save()

    if not before:
        frappe.throw("Original commitment is unavailable.")

    for field in ("company", "customer", "recovery_account", "commitment_type",
                  "source_followup", "promised_amount", "promised_date",
                  "commitment_date", "commitment_datetime"):
        if doc.get(field) != before.get(field):
            frappe.throw("Protected commitment field: " + field)

    for field in ("received_amount", "remaining_amount", "commitment_status", "last_checked"):
        if doc.get(field) != before.get(field):
            context = AUTHORIZED_FINANCIAL_UPDATE.get()
            if not (context and context[0] is doc and field in context[1]
                    and doc.get(field) == context[1][field]):
                frappe.throw("Only payment matching can update a commitment balance.")


def check_legacy_matching(settings):
    if frappe.db.exists(
        "Recovery Payment Allocation",
        {
            "company": settings.company,
            "allocation_source": ["in", ["Manual", "Automatic"]],
        },
    ):
        frappe.throw(
            "Historical allocations require review before matching."
        )


    if frappe.db.exists(
        DT,
        {
            "company": settings.company,
            "commitment_type": [
                "in", ["One-time", "Recurring Installment"]
            ],
        },
    ):
        frappe.throw(
            "Historical commitments require review before matching."
        )
