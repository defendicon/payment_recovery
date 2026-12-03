from contextvars import ContextVar
from decimal import Decimal, InvalidOperation

import frappe

from frappe.utils import today, getdate, now_datetime, cint

from payment_recovery.recovery import (
    get_settings,
    get_customer_balances,
    get_customer_balance,
    get_exclusion_reason,
)
from payment_recovery.security.policies import require_account
from payment_recovery.followup import ACTIVE_STATUSES


DT = "Customer Payment Commitment"
ACCOUNT = "Customer Recovery Account"

AUTHORIZED_INSERT = ContextVar(
    "commitment_authorized_insert",
    default=None,
)

PURPOSES = {
    "GENERAL_RECOVERY": "General Recovery",
    "SPECIFIC_INVOICE": "Specific Invoice",
    "OPENING_BALANCE": "Opening Balance",
    "SPECIAL_SETTLEMENT": "Special Settlement",
    "OTHER": "Other",
}

INVOICE_PURPOSES = {
    "SPECIFIC_INVOICE",
    "OPENING_BALANCE",
}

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


def text(value, label, maximum=140, required=True):

    if value is None:
        value = ""

    if not isinstance(value, str):
        frappe.throw("Invalid " + label)

    value = value.strip()

    if len(value) > maximum or (required and not value):
        frappe.throw("Invalid " + label)

    return value


def validate_request(
    commitment_title,
    purpose_code,
    promised_amount,
    promised_date,
    purpose_invoice=None,
    purpose_description=None,
    remarks=None,
):

    title = text(commitment_title, "commitment title")

    if purpose_code not in PURPOSES:
        frappe.throw("Invalid payment purpose.")

    invoice = text(
        purpose_invoice,
        "invoice reference",
        required=purpose_code in INVOICE_PURPOSES,
    )

    if invoice and purpose_code not in INVOICE_PURPOSES:
        frappe.throw("Invoice not permitted for this purpose.")

    description = text(
        purpose_description,
        "purpose description",
        maximum=1000,
        required=purpose_code in ("SPECIAL_SETTLEMENT", "OTHER"),
    )

    if not promised_date:
        frappe.throw("Select promised payment date.")

    due = getdate(promised_date)

    if due < getdate(today()):
        frappe.throw("Promised date cannot be in the past.")

    return {
        "commitment_title": title,
        "purpose_code": purpose_code,
        "purpose_invoice": invoice or None,
        "purpose_description": description,
        "promised_amount": money(promised_amount, positive=True),
        "promised_date": due,
        "remarks": text(
            remarks, "remarks", maximum=4000, required=False
        ),
    }


def authorize_account(
    name,
    settings,
    lock=False,
    allow_settled=False,
):

    actor = frappe.session.user

    if (
        not actor
        or actor == "Guest"
        or not frappe.db.get_value("User", actor, "enabled")
    ):
        frappe.throw("Access denied.", frappe.PermissionError)

    name = text(name, "recovery account")

    account = frappe.get_doc(ACCOUNT, name)

    require_account(account, "create_commitment")

    account.check_permission("read")

    if lock:
        account = frappe.get_doc(
            ACCOUNT, name, for_update=True
        )

        require_account(account, "create_commitment")
        account.check_permission("read")

    if account.company != settings.company:
        frappe.throw("Invalid recovery company.")

    permitted_statuses = (
        ("Active", "Settled")
        if allow_settled
        else ("Active",)
    )

    if account.recovery_status not in permitted_statuses:
        frappe.throw("Recovery account is not active.")

    customer = frappe.get_doc("Customer", account.customer)

    customer.check_permission("read")

    if customer.disabled:
        frappe.throw("Customer is disabled.")

    return account


def validate_feature_access(settings):

    if not settings.enabled:
        frappe.throw("Payment Recovery is disabled.")

    if not settings.enable_advanced_commitments:
        frappe.throw("Advanced commitments are disabled.")

    if settings.enable_payment_matching:
        frappe.throw(
            "Disable legacy payment matching before "
            "creating advanced commitments."
        )


def get_active_commitments(account, lock=False):

    query = """
        SELECT name, recovery_account, company, customer,
               promised_amount, received_amount,
               remaining_amount, promised_date,
               commitment_title, commitment_type,
               purpose_code, purpose_invoice,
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


def live_outstanding(account, settings, lock=False):

    row = get_customer_balance(
        settings,
        account.customer,
        lock=lock,
    )

    if not row or row.disabled:
        frappe.throw("Customer is not eligible for recovery.")

    if get_exclusion_reason(row, settings):
        frappe.throw("Customer is excluded from recovery.")

    balance = money(row.outstanding)

    if (
        balance <= ZERO
        or balance < money(settings.minimum_balance or 0)
    ):
        frappe.throw("No eligible outstanding balance.")

    return balance


def calculate_capacity(balance, existing, requested):

    reserved = sum(
        (
            money(row.remaining_amount)
            for row in existing
        ),
        ZERO,
    )

    available = max(ZERO, balance - reserved)

    if requested > available:
        frappe.throw(
            "Commitment exceeds uncommitted outstanding."
        )

    return {
        "outstanding": float(balance),
        "reserved": float(reserved),
        "available": float(available),
        "requested": float(requested),
        "available_after": float(available - requested),
        "active_commitments": len(existing),
    }


def validate_invoice(account, settings, currency, request, rows, lock):

    name = request["purpose_invoice"]

    if not name:
        return None

    invoice = frappe.get_doc("Sales Invoice", name)

    invoice.check_permission("read")

    if lock:
        invoice = frappe.get_doc(
            "Sales Invoice", name, for_update=True
        )
        invoice.check_permission("read")

    required = {
        "company", "customer", "posting_date",
        "currency", "debit_to", "is_return",
        "is_opening", "outstanding_amount",
    }

    permitted = set(
        frappe.get_meta("Sales Invoice")
        .get_permitted_fieldnames(
            user=frappe.session.user,
            permission_type="read",
        )
    )

    if not required.issubset(permitted):
        frappe.throw(
            "Invoice financial field access denied.",
            frappe.PermissionError,
        )

    if (
        invoice.company != account.company
        or invoice.customer != account.customer
        or invoice.debit_to != settings.receivable_account
    ):
        frappe.throw("Invoice scope mismatch.", frappe.PermissionError)

    if (
        invoice.docstatus != 1
        or cint(invoice.is_return)
        or invoice.currency != currency
        or getdate(invoice.posting_date) > getdate(today())
    ):
        frappe.throw("Invoice is not eligible for a commitment.")

    if invoice.is_opening not in ("Yes", "No"):
        frappe.throw("Invalid invoice opening status.")

    expected = (
        "Yes"
        if request["purpose_code"] == "OPENING_BALANCE"
        else "No"
    )

    if invoice.is_opening != expected:
        frappe.throw("Select the correct invoice payment purpose.")

    reserved = [
        row for row in rows
        if row.purpose_invoice == name
    ]

    return calculate_capacity(
        money(invoice.outstanding_amount),
        reserved,
        request["promised_amount"],
    )


def prepare(recovery_account, request, lock=False):

    settings = get_settings()
    validate_feature_access(settings)

    account = authorize_account(
        recovery_account, settings, lock=lock
    )

    currency = frappe.db.get_value(
        "Company", account.company, "default_currency"
    )

    receivable_currency = frappe.db.get_value(
        "Account",
        settings.receivable_account,
        "account_currency",
    )

    if not currency or currency != receivable_currency:
        frappe.throw("Receivable currency requires review.")

    rows = get_active_commitments(account, lock=lock)

    from payment_recovery.commitments.agreements import (
        reserved_agreements,
        reservation_rows,
    )

    agreements = reserved_agreements(
        account,
        lock=lock,
    )

    if (
        (rows or agreements)
        and not settings.enable_multiple_commitments
    ):
        frappe.throw(
            "An active commitment or agreement already exists."
        )

    financial_rows = rows + reservation_rows(agreements)

    capacity = calculate_capacity(
        live_outstanding(account, settings, lock=lock),
        financial_rows,
        request["promised_amount"],
    )

    invoice_capacity = validate_invoice(
        account,
        settings,
        currency,
        request,
        financial_rows,
        lock,
    )

    return {
        "account": account,
        "currency": currency,
        "capacity": capacity,
        "invoice_capacity": invoice_capacity,
        "existing": rows,
    }


def preview_commitment(recovery_account, request):

    prepared = prepare(recovery_account, request)

    return {
        "status": "VALIDATED",
        "currency": prepared["currency"],
        "customer_capacity": prepared["capacity"],
        "invoice_capacity": prepared["invoice_capacity"],
    }


def create_commitment(recovery_account, request):

    prepared = prepare(
        recovery_account, request, lock=True
    )

    account = prepared["account"]

    for row in prepared["existing"]:

        if (
            row.commitment_title == request["commitment_title"]
            and row.purpose_code == request["purpose_code"]
            and (row.purpose_invoice or None)
                == request["purpose_invoice"]
            and money(row.promised_amount)
                == request["promised_amount"]
            and getdate(row.promised_date)
                == request["promised_date"]
        ):
            frappe.throw("An identical active commitment exists.")

    amount = float(request["promised_amount"])

    doc = frappe.new_doc(DT)

    doc.update({
        **request,
        "company": account.company,
        "customer": account.customer,
        "recovery_account": account.name,
        "assigned_user": (
            account.assigned_user or frappe.session.user
        ),
        "commitment_type": "One-time",
        "commitment_currency": prepared["currency"],
        "commitment_datetime": now_datetime(),
        "commitment_date": today(),
        "promised_amount": amount,
        "received_amount": 0,
        "remaining_amount": amount,
        "commitment_status": (
            "Due Today"
            if request["promised_date"] == getdate(today())
            else "Upcoming"
        ),
    })

    insert_authorized(doc)

    return {
        "status": "CREATED",
        "commitment": doc.name,
        "commitment_status": doc.commitment_status,
        "customer_capacity": prepared["capacity"],
        "invoice_capacity": prepared["invoice_capacity"],
    }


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

    fields = (
        "company", "customer", "recovery_account",
        "commitment_type", "commitment_title",
        "purpose_code", "purpose_invoice",
        "purpose_description", "commitment_currency",
        "recurring_agreement", "installment_number",
        "installment_key", "scheduled_due_date",
        "generation_source", "generated_by", "generated_on",
        "is_catch_up_installment",
    )

    for field in fields:

        if (doc.get(field) or "") != (before.get(field) or ""):
            frappe.throw("Protected commitment field: " + field)

    if (
        before.commitment_type in (
            "One-time", "Recurring Installment"
        )
        or (
            before.commitment_type == "Legacy"
            and (
                get_settings().get("enable_purpose_matching")
                or get_settings().get("enable_commitment_lifecycle")
                or frappe.db.exists(
                    "Recovery Lifecycle Request",
                    {
                        "reference_doctype": DT,
                        "reference_name": doc.name,
                        "request_status": "Applied",
                    },
                )
            )
        )
    ):

        for field in (
            "promised_amount", "promised_date",
            "received_amount", "remaining_amount",
            "commitment_status", "commitment_date",
            "commitment_datetime",
        ):

            if doc.get(field) != before.get(field):

                from payment_recovery.commitments.lifecycle import (
                    is_authorized_change,
                )

                if is_authorized_change(doc, field):
                    continue

                context = AUTHORIZED_FINANCIAL_UPDATE.get()

                if (
                    context
                    and context[0] is doc
                    and field in context[1]
                    and doc.get(field) == context[1][field]
                ):
                    continue

                frappe.throw(
                    "Use the authorized lifecycle service."
                )


def check_legacy_matching(settings):

    if settings.get("enable_purpose_matching"):
        frappe.throw(
            "Legacy and advanced payment matching "
            "cannot operate simultaneously."
        )

    if frappe.db.exists(
        "DocType", "Recovery Payment Instruction"
    ) and frappe.db.exists(
        "Recovery Payment Instruction",
        {"company": settings.company},
    ):
        frappe.throw(
            "Payment instruction history requires advanced matching."
        )

    if frappe.db.exists(
        "Recovery Payment Allocation",
        {
            "company": settings.company,
            "allocation_source": ["in", ["Manual", "Automatic"]],
        },
    ):
        frappe.throw(
            "Advanced allocation history requires advanced matching."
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
            "Advanced commitments require purpose-aware "
            "payment matching."
        )
