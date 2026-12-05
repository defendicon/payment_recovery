import hashlib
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

from payment_recovery.commitments import service, schedule

from payment_recovery.recovery import get_settings

from payment_recovery.security.policies import require_account


DT = "Recurring Payment Agreement"

RESERVED_STATUSES = (
    "Pending Approval",
    "Approved",
    "Active",
    "Suspended",
)

AUTHORIZED_DOCUMENT = ContextVar(
    "authorized_recurring_agreement",
    default=None,
)


def canonical(value):

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def fingerprint(value):

    return hashlib.sha256(
        canonical(value).encode("utf-8")
    ).hexdigest()


def validate_feature(settings):

    service.validate_feature_access(settings)

    if not settings.enable_recurring_commitments:

        frappe.throw("Recurring agreements are disabled.")


def get_currency(account, settings):

    currency = frappe.db.get_value(
        "Company",
        account.company,
        "default_currency",
    )

    receivable = frappe.db.get_value(
        "Account",
        settings.receivable_account,
        "account_currency",
    )

    if not currency or currency != receivable:

        frappe.throw("Unsupported agreement currency.")

    return currency


def parse_list(value):

    if isinstance(value, str):

        value = frappe.parse_json(value)

    return value


def build_configuration(
    account,
    settings,
    agreement_title,
    agreement_model,
    installment_amount,
    start_date,
    end_date,
    frequency,
    interval=1,
    working_days=None,
    holidays=None,
    agreement_amount=None,
    purpose_code="GENERAL_RECOVERY",
    purpose_invoice=None,
    purpose_description=None,
    remarks=None,
):

    working_days = parse_list(working_days)

    holidays = parse_list(holidays)

    day_indexes = schedule.validate_weekdays(
        working_days
    )

    holiday_dates = schedule.validate_holidays(
        holidays
    )

    working_days = [
        schedule.WEEKDAYS[i]
        for i in day_indexes
    ]

    holidays = sorted(
        day.isoformat()
        for day in holiday_dates
    )

    result = schedule.build_schedule(

        agreement_model=agreement_model,

        installment_amount=installment_amount,

        start_date=start_date,

        end_date=end_date,

        frequency=frequency,

        interval=interval,

        working_days=working_days,

        holidays=holidays,

        agreement_amount=agreement_amount,

    )

    if getdate(result["start_date"]) < getdate(today()):

        frappe.throw("Backdated agreements are not supported.")

    request = service.validate_request(

        agreement_title,

        purpose_code,

        (
            result["agreement_amount"]
            or result["installment_amount"]
        ),

        result["start_date"],

        purpose_invoice,

        purpose_description,

        remarks,

    )

    if (
        agreement_model == "Running Business"
        and request["purpose_invoice"]
    ):

        frappe.throw(
            "Running Business agreements cannot reserve "
            "a specific invoice."
        )

    configuration = {

        "recovery_account": account.name,

        "company": account.company,

        "customer": account.customer,

        "currency": get_currency(account, settings),

        "agreement_title":
            request["commitment_title"],

        "agreement_model": agreement_model,

        "installment_amount":
            result["installment_amount"],

        "agreement_amount":
            result["agreement_amount"],

        "start_date": result["start_date"],

        "end_date": result["end_date"],

        "frequency": result["frequency"],

        "interval": result["interval"],

        "working_days": working_days,

        "holidays": holidays,

        "purpose_code": request["purpose_code"],

        "purpose_invoice": request["purpose_invoice"],

        "purpose_description":
            request["purpose_description"],

        "remarks": request["remarks"],

    }

    return {

        "configuration": configuration,

        "schedule": result,

    }


def verify_snapshot(document):

    try:

        snapshot = json.loads(
            document.schedule_snapshot
        )

    except (ValueError, TypeError):

        frappe.throw("Invalid agreement schedule.")

    if not hmac.compare_digest(
        fingerprint(snapshot),
        str(document.schedule_fingerprint or ""),
    ):

        frappe.throw("Agreement schedule integrity mismatch.")

    config = snapshot["configuration"]

    calculated = schedule.build_schedule(

        config["agreement_model"],

        config["installment_amount"],

        config["start_date"],

        config["end_date"],

        config["frequency"],

        config["interval"],

        config["working_days"],

        config["holidays"],

        config["agreement_amount"],

    )

    if calculated != snapshot["schedule"]:

        frappe.throw("Stored agreement schedule mismatch.")

    expected = document_fields(snapshot)

    for field, value in expected.items():

        if field in (
            "schedule_snapshot",
            "schedule_fingerprint",
        ):
            continue

        actual = document.get(field)

        if field in (
            "agreement_amount",
            "installment_amount",
            "expected_total",
        ):

            equal = (
                service.money(actual or 0)
                == service.money(value or 0)
            )

        else:

            equal = str(actual or "") == str(value or "")

        if not equal:

            frappe.throw(
                "Agreement configuration mismatch: "
                + field
            )

    return snapshot


def reserved_agreements(account, lock=False, exclude=None):

    if not frappe.db.exists("DocType", DT):

        return []

    query = """
        SELECT *
        FROM `tabRecurring Payment Agreement`
        WHERE company = %s
          AND customer = %s
          AND agreement_status IN %s
        ORDER BY name
    """

    if lock:

        query += " FOR UPDATE"

    rows = frappe.db.sql(

        query,

        (
            account.company,
            account.customer,
            RESERVED_STATUSES,
        ),

        as_dict=True,

    )

    result = []

    for row in rows:

        if row.recovery_account != account.name:

            frappe.throw(
                "Agreement recovery account mismatch."
            )

        from payment_recovery.commitments.generation import (
            reconcile,
        )

        history = reconcile(row, lock=lock)

        row["_parent_reserved"] = history["parent_reserved"]

        if row.name != exclude:

            result.append(row)

    return result


def reservation_rows(agreements):

    result = []

    for row in agreements:

        if row.agreement_model == "Running Business":

            if service.money(row.agreement_amount or 0):

                frappe.throw(
                    "Running agreement contains fixed amount."
                )

            continue

        if row.agreement_model != "Fixed Outstanding":

            frappe.throw("Unknown agreement model.")

        if row.get("_parent_reserved") is None:

            frappe.throw(
                "Agreement reservation must be reconciled."
            )

        amount = service.money(
            row["_parent_reserved"]
        )

        if amount == service.ZERO:
            continue

        result.append(

            frappe._dict(

                remaining_amount=amount,

                purpose_invoice=row.purpose_invoice,

            )

        )

    return result


def check_overlap(existing, snapshot):

    config = snapshot["configuration"]

    for row in existing:

        old = verify_snapshot(row)["configuration"]

        # Ignore title and remarks when identifying
        # financially identical agreements.

        fields = (
            "agreement_model",
            "installment_amount",
            "agreement_amount",
            "start_date",
            "end_date",
            "frequency",
            "interval",
            "working_days",
            "holidays",
            "purpose_code",
            "purpose_invoice",
        )

        if all(
            old.get(key) == config.get(key)
            for key in fields
        ):

            frappe.throw("An identical agreement already exists.")

        overlap = (
            old["start_date"] <= config["end_date"]
            and old["end_date"] >= config["start_date"]
        )

        if (
            overlap
            and old["agreement_model"] == "Running Business"
            and config["agreement_model"] == "Running Business"
        ):

            frappe.throw(
                "An overlapping running agreement already exists."
            )


def validate_capacity(
    account,
    settings,
    snapshot,
    lock=False,
    exclude=None,
):

    config = snapshot["configuration"]

    existing = reserved_agreements(
        account,
        lock=lock,
        exclude=exclude,
    )

    commitments = service.get_active_commitments(
        account,
        lock=lock,
    )

    if (
        (existing or commitments)
        and not settings.enable_multiple_commitments
    ):

        frappe.throw(
            "Multiple commitments and agreements are disabled."
        )

    check_overlap(existing, snapshot)

    rows = commitments + reservation_rows(existing)

    fixed = service.money(
        config["agreement_amount"] or 0
    )

    customer_capacity = service.calculate_capacity(

        service.live_outstanding(account, settings, lock=lock),

        rows,

        fixed,

    )

    invoice_capacity = service.validate_invoice(

        account,

        settings,

        config["currency"],

        {

            "purpose_invoice":
                config["purpose_invoice"],

            "purpose_code":
                config["purpose_code"],

            "promised_amount": fixed,

        },

        rows,

        lock,

    )

    return {

        "customer_capacity": customer_capacity,

        "invoice_capacity": invoice_capacity,

    }


def document_fields(snapshot):

    config = snapshot["configuration"]

    result = snapshot["schedule"]

    fields = {

        key: config[key]

        for key in (

            "recovery_account",

            "company",

            "customer",

            "currency",

            "agreement_title",

            "agreement_model",

            "purpose_code",

            "purpose_invoice",

            "purpose_description",

            "start_date",

            "end_date",

            "frequency",

            "installment_amount",

            "agreement_amount",

            "remarks",

        )

    }

    fields.update({

        "frequency_interval":
            config["interval"],

        "holiday_policy": "Skip",

        "excluded_holidays":
            "\\n".join(config["holidays"]),

        "purpose_review_required": int(

            config["purpose_code"] in (
                "SPECIAL_SETTLEMENT", "OTHER"
            )

        ),

        "scheduled_installments":
            result["installment_count"],

        "expected_total":
            result["expected_total"],

        "first_payment_date":
            result["first_payment_date"],

        "last_payment_date":
            result["last_payment_date"],

        "schedule_version": 1,

        "schedule_snapshot": canonical(snapshot),

        "schedule_fingerprint": fingerprint(snapshot),

    })

    for day in schedule.WEEKDAYS:

        fields["allow_" + day.lower()] = int(
            day in config["working_days"]
        )

    return fields


def prepare(
    recovery_account,
    configuration,
    lock=False,
):

    settings = get_settings()

    validate_feature(settings)

    account = service.authorize_account(

        recovery_account,

        settings,

        lock=lock,

    )

    if not isinstance(configuration, dict):

        frappe.throw("Invalid agreement configuration.")

    snapshot = build_configuration(

        account,

        settings,

        **configuration,

    )

    capacity = validate_capacity(

        account,

        settings,

        snapshot,

        lock=lock,

    )

    return account, snapshot, capacity


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def preview_agreement(recovery_account, configuration, company=None):

    if isinstance(configuration, str):

        configuration = frappe.parse_json(configuration)

    account, snapshot, capacity = prepare(

        recovery_account,

        configuration,

    )

    return {

        "status": "VALIDATED",

        **snapshot,

        "schedule_fingerprint": fingerprint(snapshot),

        **capacity,

    }


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def create_agreement(
    recovery_account,
    configuration,
    expected_fingerprint,
    company=None,
):

    if isinstance(configuration, str):

        configuration = frappe.parse_json(configuration)

    account, snapshot, capacity = prepare(

        recovery_account,

        configuration,

        lock=True,

    )

    if not hmac.compare_digest(

        fingerprint(snapshot),

        str(expected_fingerprint or ""),

    ):

        frappe.throw("Agreement preview changed.")

    doc = frappe.new_doc(DT)

    doc.update({

        **document_fields(snapshot),

        "assigned_user": (
            account.assigned_user or frappe.session.user
        ),

        "agreement_status": "Pending Approval",

        "requested_by": frappe.session.user,

        "requested_on": now_datetime(),

    })

    save_authorized(doc)

    return {

        "status": "CREATED",

        "agreement": doc.name,

        "agreement_status": doc.agreement_status,

        "schedule_fingerprint":
            doc.schedule_fingerprint,

        **capacity,

    }


def save_authorized(document):

    token = AUTHORIZED_DOCUMENT.set(document)

    try:

        if document.is_new():

            document.insert(ignore_permissions=True)

        else:

            document.save(ignore_permissions=True)

    finally:

        AUTHORIZED_DOCUMENT.reset(token)


def validate_document(document):

    if AUTHORIZED_DOCUMENT.get() is not document:

        frappe.throw(

            "Use the authorized agreement service.",

            frappe.PermissionError,

        )

    verify_snapshot(document)


def reviewer_account(document, settings, lock=False):

    user = frappe.session.user

    if (
        user == "Guest"
        or not frappe.db.get_value("User", user, "enabled")
    ):

        frappe.throw("Access denied.", frappe.PermissionError)

    account = frappe.get_doc(

        service.ACCOUNT,

        document.recovery_account,

        for_update=lock,

    )

    require_account(account, "approve_credit")

    account.check_permission("read")

    frappe.get_doc(

        "Customer", account.customer

    ).check_permission("read")

    if (

        account.company != settings.company

        or account.company != document.company

        or account.customer != document.customer

    ):

        frappe.throw(

            "Agreement scope mismatch.",

            frappe.PermissionError,

        )

    return account


@frappe.whitelist(methods=["POST"])
@company_endpoint()
def transition_agreement(
    agreement,
    action,
    expected_fingerprint,
    reason,
    company=None,
):

    reason = service.text(

        reason,

        "decision reason",

        maximum=2000,

    )

    settings = get_settings()

    validate_feature(settings)

    document = frappe.get_doc(DT, agreement)

    account = reviewer_account(
        document, settings, lock=True
    )

    document = frappe.get_doc(

        DT, agreement, for_update=True

    )

    reviewer_account(document, settings)

    if document.recovery_account != account.name:

        frappe.throw("Agreement recovery account changed.")

    if document.requested_by == frappe.session.user:

        frappe.throw(

            "Agreement creator cannot approve, reject "
            "or activate their own agreement.",

            frappe.PermissionError,

        )

    transitions = {

        ("Pending Approval", "Approve"): "Approved",

        ("Pending Approval", "Reject"): "Rejected",

        ("Approved", "Activate"): "Active",

    }

    target = transitions.get(

        (document.agreement_status, action)

    )

    if not target:

        frappe.throw("Invalid agreement transition.")

    snapshot = verify_snapshot(document)

    if not hmac.compare_digest(

        document.schedule_fingerprint,

        str(expected_fingerprint or ""),

    ):

        frappe.throw("Reviewed agreement has changed.")

    capacity = None

    if action != "Reject":

        if account.recovery_status != "Active":

            frappe.throw("Recovery account is not active.")

        if getdate(document.start_date) < getdate(today()):

            frappe.throw(
                "Agreement start date has passed."
            )

        if get_currency(account, settings) != document.currency:

            frappe.throw("Agreement currency changed.")

        capacity = validate_capacity(

            account,

            settings,

            snapshot,

            lock=True,

            exclude=document.name,

        )

    document.agreement_status = target

    if action in ("Approve", "Reject"):

        document.decision_by = frappe.session.user

        document.decision_on = now_datetime()

        document.decision_reason = reason

    else:

        if (
            not document.decision_by
            or not document.decision_on
            or document.decision_by == document.requested_by
        ):

            frappe.throw("Invalid approval history.")

        document.activated_by = frappe.session.user

        document.activated_on = now_datetime()

        document.status_reason = reason

    save_authorized(document)

    return {

        "status": "SUCCESS",

        "agreement": document.name,

        "agreement_status": target,

        "capacity": capacity,

    }
