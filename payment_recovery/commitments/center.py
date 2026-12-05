from payment_recovery.configuration.scope import company_endpoint
import frappe

from frappe.utils import cint, getdate, today

from payment_recovery.recovery import get_settings

from payment_recovery.security.policies import (
    can,
    require,
    can_access_company,
    require_account,
)

from payment_recovery.security.document_access import (
    allowed_accounts,
)

from payment_recovery.commitments import service


ACCOUNT = "Customer Recovery Account"


REGISTERS = {
    "Reviews": {
        "doctype": "Recovery Financial Review",
        "status": "review_status",
        "fields": ["name", "recovery_account", "customer", "operation",
                   "reference_name", "review_message", "suggested_action",
                   "review_status", "last_seen", "occurrences",
                   "acknowledged_by", "acknowledged_on", "acknowledgement_reason"],
        "order": "last_seen desc, name asc",
    },


    "Commitments": {

        "doctype": "Customer Payment Commitment",

        "status": "commitment_status",

        "fields": [
            "name",
            "recovery_account",
            "customer",
            "commitment_title",
            "commitment_type",
            "purpose_code",
            "purpose_invoice",
            "promised_date",
            "promised_amount",
            "received_amount",
            "remaining_amount",
            "commitment_status",
            "recurring_agreement",
        ],

        "order": "promised_date asc, name asc",

    },

    "Agreements": {

        "doctype": "Recurring Payment Agreement",

        "status": "agreement_status",

        "fields": [
            "name",
            "recovery_account",
            "customer",
            "agreement_title",
            "agreement_model",
            "purpose_code",
            "start_date",
            "end_date",
            "frequency",
            "installment_amount",
            "agreement_amount",
            "expected_total",
            "scheduled_installments",
            "generated_installments",
            "agreement_status",
            "schedule_fingerprint",
            "requested_by",
        ],

        "order": "modified desc, name asc",

    },

    "Instructions": {

        "doctype": "Recovery Payment Instruction",

        "status": "instruction_status",

        "fields": [
            "name",
            "recovery_account",
            "customer",
            "payment_entry",
            "purpose_code",
            "recurring_agreement",
            "target_commitment",
            "confirmed_amount",
            "confirmed_by",
            "confirmed_on",
            "instruction_status",
        ],

        "order": "confirmed_on desc, name asc",

    },

    "Approvals": {

        "doctype": "Recovery Lifecycle Request",

        "status": "request_status",

        "fields": [
            "name",
            "recovery_account",
            "customer",
            "reference_doctype",
            "reference_name",
            "requested_action",
            "request_status",
            "request_reason",
            "requested_by",
            "requested_on",
            "request_fingerprint",
            "reviewed_by",
            "reviewed_on",
        ],

        "order": "requested_on desc, name asc",

    },

    "Allocations": {

        "doctype": "Recovery Payment Allocation",

        "status": "allocation_status",

        "fields": [
            "name",
            "customer",
            "commitment",
            "payment_entry",
            "posting_date",
            "allocated_amount",
            "allocation_source",
            "purpose_code",
            "reference_invoice",
            "allocated_by",
            "allocation_status",
        ],

        "order": "posting_date desc, name asc",

    },

}


FEATURES = (
    "enable_financial_review",

    "enable_advanced_commitments",
    "enable_multiple_commitments",
    "enable_recurring_commitments",
    "enable_installment_generation",
    "enable_purpose_matching",
    "enable_split_allocation",
    "enable_advance_allocation",
    "enable_payment_instructions",
    "enable_auto_invoice_matching",
    "enable_commitment_status_sync",
    "enable_commitment_lifecycle",
    "enable_commitment_amount_revision",
    "enable_agreement_lifecycle",
    "enable_agreement_schedule_revision",
    "enable_installment_scheduler",
    "enable_advanced_matching_scheduler",

)


def access(recovery_account=None):

    require("view_dashboard")

    settings = get_settings()

    if not can_access_company(settings.company):

        frappe.throw(
            "Company access denied.",
            frappe.PermissionError,
        )

    if not frappe.has_permission(
        ACCOUNT,
        "read",
    ):

        frappe.throw(
            "Recovery access denied.",
            frappe.PermissionError,
        )

    names = [name for name in allowed_accounts()
             if frappe.has_permission(ACCOUNT, "read", doc=name)]

    if recovery_account:

        if recovery_account not in names:

            frappe.throw(
                "Recovery account access denied.",
                frappe.PermissionError,
            )

        account = frappe.get_doc(
            ACCOUNT,
            recovery_account,
        )

        require_account(
            account,
            "view_dashboard",
        )

        account.check_permission("read")

        names = [recovery_account]

    return settings, names


def scoped_filters(register, settings, names):

    filters = {
        "company": settings.company,
    }

    if register == "Allocations":

        commitments = frappe.get_all(

            "Customer Payment Commitment",

            filters={
                "company": settings.company,
                "recovery_account": ["in", names],
            },

            pluck="name",

        )

        if not commitments:

            return None

        filters["commitment"] = [
            "in", commitments
        ]

    else:

        filters["recovery_account"] = [
            "in", names
        ]

    return filters


def bounded_integer(value, minimum, maximum):

    result = cint(value)

    if not minimum <= result <= maximum:

        frappe.throw(
            "Invalid pagination value."
        )

    return result


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_context(recovery_account=None, company=None):

    settings, names = access(
        recovery_account
    )

    rows = []

    if names:

        rows = frappe.get_all(

            ACCOUNT,

            filters={
                "name": ["in", names],
                "company": settings.company,
            },

            fields=[
                "name",
                "customer",
                "customer_name",
                "assigned_user",
                "recovery_status",
                "outstanding_balance",
            ],

            order_by="customer_name asc",

        )

    return {

        "company": settings.company,

        "currency": frappe.db.get_value(
            "Company",
            settings.company,
            "default_currency",
        ),

        "user": frappe.session.user,

        "accounts": rows,

        "features": {
            key: bool(settings.get(key))
            for key in FEATURES
        },

        "system_enabled": bool(settings.enabled),

        "legacy_matching": bool(
            settings.enable_payment_matching
        ),

        "permissions": {

            "create": can("create_commitment"),

            "approve": can("approve_credit"),

            "audit": can("view_audit"),

            "settings": can("manage_settings"),

            "automation": can("manage_automation"),

        },

    }


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def list_register(
    register,
    recovery_account=None,
    status=None,
    search=None,
    page=1,
    page_size=25,
    company=None,
):

    if register not in REGISTERS:

        frappe.throw("Invalid recovery register.")

    page = bounded_integer(
        page, 1, 100000
    )

    page_size = bounded_integer(
        page_size, 1, 100
    )

    settings, names = access(
        recovery_account
    )

    definition = REGISTERS[register]

    empty = {
        "rows": [],
        "total": 0,
        "page": page,
        "page_size": page_size,
    }

    if not names:

        return empty

    filters = scoped_filters(
        register,
        settings,
        names,
    )

    if filters is None:

        return empty

    if register == "Commitments" and status in service.ACTIVE_STATUSES:
        filters["commitment_status"] = ["in", list(service.ACTIVE_STATUSES)]
        filters["remaining_amount"] = [">", 0]
        if status == "Upcoming":
            filters["promised_date"] = [">", today()]
            filters["received_amount"] = 0
        elif status == "Due Today":
            filters["promised_date"] = today()
            filters["received_amount"] = 0
        elif status == "Broken Promise":
            filters["promised_date"] = ["<", today()]
            filters["received_amount"] = 0
        elif status == "Partially Paid - Overdue":
            filters["promised_date"] = ["<", today()]
            filters["received_amount"] = [">", 0]
        elif status == "Partially Paid":
            filters["promised_date"] = [">=", today()]
            filters["received_amount"] = [">", 0]
    elif status and status != "All":

        filters[definition["status"]] = (
            service.text(
                status,
                "register status",
                maximum=80,
            )
        )

    or_filters = []

    if search:

        term = service.text(
            search,
            "search term",
            maximum=100,
        )

        term = "%" + term + "%"

        for field in ("name", "customer"):

            or_filters.append([
                field,
                "like",
                term,
            ])

    rows = frappe.get_all(

        definition["doctype"],

        filters=filters,

        or_filters=or_filters,

        fields=definition["fields"],

        order_by=definition["order"],

        limit_start=(page - 1) * page_size,

        limit_page_length=page_size + 1,

    )

    has_more = len(rows) > page_size

    rows = rows[:page_size]

    for row in rows:

        if register == "Commitments":
            decorate_commitment(row)

        if register == "Approvals":

            row["can_review"] = bool(

                can("approve_credit")

                and row.request_status == "Pending Approval"

                and row.requested_by != frappe.session.user

            )

            row["can_withdraw"] = bool(

                row.request_status == "Pending Approval"

                and row.requested_by == frappe.session.user

            )

        if register == "Agreements":

            row["can_review"] = bool(

                can("approve_credit")

                and row.requested_by != frappe.session.user

            )

    return {

        "rows": rows,

        "page": page,

        "page_size": page_size,

        "has_more": has_more,

    }


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_summary(recovery_account=None, company=None):

    settings, names = access(
        recovery_account
    )

    summary = {

        "active_commitments": 0,

        "committed_remaining": 0,

        "due_today": 0,

        "overdue": 0,

        "active_agreements": 0,

        "pending_agreement_approvals": 0,

        "pending_lifecycle_approvals": 0,

        "active_instructions": 0,

        "closure_candidates": 0,
        "open_reviews": 0,

    }

    if not names:

        return summary

    commitments = frappe.get_all(

        "Customer Payment Commitment",

        filters={

            "company": settings.company,

            "recovery_account": ["in", names],

            "commitment_status": [
                "in",
                list(service.ACTIVE_STATUSES),
            ],

        },

        fields=[
            "remaining_amount",
            "promised_date",
        ],

    )

    current = getdate(today())

    summary["active_commitments"] = len(
        commitments
    )

    for row in commitments:

        amount = service.money(
            row.remaining_amount or 0
        )

        summary["committed_remaining"] += float(
            amount
        )

        if getdate(row.promised_date) == current:

            summary["due_today"] += float(
                amount
            )

        elif getdate(row.promised_date) < current:

            summary["overdue"] += float(
                amount
            )

    scope = {

        "company": settings.company,

        "recovery_account": ["in", names],

    }

    for key, dt, field, value in (

        (
            "active_agreements",
            "Recurring Payment Agreement",
            "agreement_status",
            "Active",
        ),

        (
            "pending_agreement_approvals",
            "Recurring Payment Agreement",
            "agreement_status",
            "Pending Approval",
        ),

        (
            "pending_lifecycle_approvals",
            "Recovery Lifecycle Request",
            "request_status",
            "Pending Approval",
        ),

        (
            "active_instructions",
            "Recovery Payment Instruction",
            "instruction_status",
            "Active",
        ),

    ):

        summary[key] = frappe.db.count(
            dt,
            {
                **scope,
                field: value,
            },
        )

    summary["open_reviews"] = frappe.db.count("Recovery Financial Review", {**scope, "review_status": "Open"})

    summary["closure_candidates"] = frappe.db.count(

        "Recurring Payment Agreement",

        {

            **scope,

            "agreement_status": [
                "in", ["Active", "Suspended"]
            ],

            "end_date": ["<", today()],

        },

    )

    for field in (
        "committed_remaining",
        "due_today",
        "overdue",
    ):

        summary[field] = round(
            summary[field], 2
        )

    return summary


@frappe.whitelist(methods=["GET"])
@company_endpoint()
def get_details(register, name, company=None):

    if register not in REGISTERS:

        frappe.throw("Invalid recovery register.")

    settings, names = access()

    definition = REGISTERS[register]

    document = frappe.get_doc(

        definition["doctype"],

        service.text(name, "record name"),

    )

    if register == "Allocations":

        reference = frappe.get_doc(

            "Customer Payment Commitment",

            document.commitment,

        )

        account_name = reference.recovery_account

    else:

        account_name = document.recovery_account

    if (

        account_name not in names

        or document.company != settings.company

    ):

        frappe.throw(
            "Recovery record access denied.",
            frappe.PermissionError,
        )

    account = frappe.get_doc(
        ACCOUNT,
        account_name,
    )

    require_account(
        account,
        "view_dashboard",
    )

    account.check_permission("read")

    if document.customer != account.customer:

        frappe.throw(
            "Recovery record scope mismatch."
        )

    result = {

        field: document.get(field)

        for field in definition["fields"]

    }

    if register == "Approvals":

        for field in (

            "original_snapshot",

            "proposed_changes",

            "review_reason",

            "execution_result",

        ):

            result[field] = document.get(field)

    elif register == "Agreements":

        result["schedule_snapshot"] = (
            document.schedule_snapshot
        )

    elif register == "Instructions":

        result["confirmation_reason"] = (
            document.confirmation_reason
        )

    elif register == "Allocations":

        for field in (

            "allocation_reason",

            "reversal_reason",

            "reversed_by",

            "reversed_on",

        ):

            result[field] = document.get(field)

    if register == "Commitments":
        decorate_commitment(result)
    return result

def decorate_commitment(row):
    row["stored_status"] = row.get("commitment_status")
    if row.get("commitment_type") == "Legacy":
        row["commitment_title"] = row.get("commitment_title") or "Legacy Commitment"
        row["purpose_code"] = row.get("purpose_code") or "Unclassified / Legacy"
    if row["stored_status"] in service.ACTIVE_STATUSES and row.get("promised_date") and (row.get("remaining_amount") or 0) > 0:
        due, current = getdate(row["promised_date"]), getdate(today())
        paid = (row.get("received_amount") or 0) > 0
        row["commitment_status"] = (
            ("Partially Paid - Overdue" if paid else "Broken Promise") if due < current
            else "Partially Paid" if paid
            else "Due Today" if due == current else "Upcoming")
    return row
