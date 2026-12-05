import hashlib
import json

from contextvars import ContextVar

from payment_recovery.configuration.scope import company_endpoint
from payment_recovery.security.read_scope import scoped_read
import frappe

from frappe.utils import today, now_datetime, getdate

from payment_recovery.recovery import get_settings

from payment_recovery.forecasting.api import build_forecast

from payment_recovery.forecasting.engine import (
    actual_receipts,
    permitted_accounts,
    money,
    ZERO,
)

from payment_recovery.forecasting.targets import management_access

DT = "Recovery Forecast Snapshot"

AUTHORIZED_SNAPSHOT = ContextVar(
    "authorized_forecast_snapshot",
    default=None,
)


def fingerprint(payload):
    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


def validate_payload_scope(document, payload):
    """Validate every nested identity against the declared company portfolio.

    Scope is historical: customer/account bindings are checked against live
    accounts when verifying, but officer reassignment does not rewrite history.
    No per-row document loads or permission bypasses returning account data.
    """
    def invalid():
        frappe.throw("Invalid forecast snapshot scope.")

    def identifier(value):
        return isinstance(value, str) and bool(value.strip())

    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        invalid()
    scope = payload.get("customer_scope")
    if not isinstance(scope, list):
        invalid()
    bindings = {}
    accounts = set()
    for row in scope:
        if not isinstance(row, dict):
            invalid()
        customer = row.get("customer")
        account = row.get("recovery_account")
        if not identifier(customer) or not identifier(account):
            invalid()
        if customer in bindings or account in accounts:
            invalid()
        bindings[customer] = account
        accounts.add(account)
    count = document.get("customer_count")
    if isinstance(count, bool) or str(count) != str(len(bindings)):
        invalid()

    # A single company-filtered lookup validates account/customer relationships.
    live = frappe.get_all(
        "Customer Recovery Account",
        filters={"company": document.company, "name": ["in", sorted(accounts)]},
        fields=["name", "customer"], limit_page_length=0,
    ) if accounts else []
    if {row.name: row.customer for row in live} != {
        account: customer for customer, account in bindings.items()
    }:
        invalid()

    for key in ("forecast", "overdue", "daily"):
        if not isinstance(payload.get(key), list):
            invalid()
    for key in ("summary", "behavioral"):
        if not isinstance(payload.get(key), dict):
            invalid()
    if not isinstance(payload["behavioral"].get("customers"), list):
        invalid()
    reconciliation = payload.get("reconciliation", {})
    if not isinstance(reconciliation, dict):
        invalid()
    if "customers" in reconciliation and not isinstance(reconciliation["customers"], list):
        invalid()
    for row in payload["forecast"] + payload["overdue"] + payload["behavioral"]["customers"]:
        if not isinstance(row, dict) or not identifier(row.get("recovery_account")):
            invalid()
    if any(not isinstance(row, dict) for row in payload["daily"]):
        invalid()
    for row in (payload["forecast"] + payload["overdue"]
                + payload["behavioral"]["customers"]
                + reconciliation.get("customers", [])):
        if not isinstance(row, dict) or not identifier(row.get("customer")):
            invalid()

    # Walk all containers, including extension fields; hiding an identity in
    # a nested object must not bypass the scope declaration.
    pending = [payload]
    while pending:
        value = pending.pop()
        if isinstance(value, list):
            pending.extend(value)
        elif isinstance(value, dict):
            if "company" in value and value["company"] != document.company:
                invalid()
            customer = value.get("customer")
            if "customer" in value:
                if not identifier(customer) or customer not in bindings:
                    invalid()
            if "recovery_account" in value:
                account = value["recovery_account"]
                if not identifier(account) or account not in accounts:
                    invalid()
                if customer is not None and bindings[customer] != account:
                    invalid()
            pending.extend(value.values())


def verify_snapshot(document):

    if fingerprint(document.snapshot_payload or "") != document.snapshot_hash:
        frappe.throw("Forecast snapshot integrity mismatch.")

    try:
        payload = json.loads(document.snapshot_payload)
    except (TypeError, ValueError):
        frappe.throw("Invalid forecast snapshot payload.")

    validate_payload_scope(document, payload)

    for field in ("company", "currency", "from_date", "to_date"):

        if str(document.get(field)) != str(payload[field]):
            frappe.throw("Forecast snapshot metadata mismatch.")

    mapping = {
        "committed_amount": "committed",
        "scheduled_amount": "scheduled",
        "estimated_amount": "behavioral_estimate",
        "projected_amount": "combined_projection",
        "overdue_amount": "overdue_backlog",
    }

    for field, key in mapping.items():

        if money(document.get(field)) != money(payload["summary"][key]):
            frappe.throw("Forecast snapshot amount mismatch.")

    return payload


def create_snapshot(settings, days=None, preview=False):

    management_access(settings)

    # Phase 5 snapshot full-company scope

    from payment_recovery.forecasting.access import (
        require_full_company,
    )

    require_full_company(settings)

    if not preview and not (
        settings.get("enable_forecasting")
        and settings.get("enable_forecast_snapshots")
    ):
        frappe.throw("Forecast snapshots are disabled.")

    # Phase 5 snapshot transaction serialization

    if not preview:

        locked = frappe.db.sql(
            """
            SELECT name
            FROM `tabCompany`
            WHERE name = %s
            FOR UPDATE
            """,
            (settings.company,),
        )

        if not locked:
            frappe.throw("Recovery company not found.")

    result = build_forecast(
        settings,
        days=days,
        preview=preview,
    )

    if result["status"] == "DISABLED":
        frappe.throw("Forecasting is disabled.")

    # Phase 5 same-period snapshot protection

    if not preview:

        existing = frappe.db.sql(
            """
            SELECT name, projected_amount
            FROM `tabRecovery Forecast Snapshot`
            WHERE company = %s
              AND forecast_date = %s
              AND from_date = %s
              AND to_date = %s
            ORDER BY generated_on ASC
            LIMIT 1 FOR UPDATE
            """,
            (
                settings.company,
                today(),
                result["from_date"],
                result["to_date"],
            ),
            as_dict=True,
        )

        if existing:

            document = frappe.get_doc(
                DT, existing[0].name
            )

            document.check_permission("read")

            verify_snapshot(document)

            return {
                "status": "ALREADY_EXISTS",
                "snapshot": document.name,
                "projected_amount": document.projected_amount,
            }

    accounts = permitted_accounts(settings)

    payload = {
        "schema_version": 1,
        "company": result["company"],
        "currency": result["currency"],
        "from_date": result["from_date"],
        "to_date": result["to_date"],
        "summary": result["summary"],
        "daily": result["daily"],
        "forecast": result["forecast"],
        "overdue": result["overdue"],
        "behavioral": result["behavioral"],
        "reconciliation": result.get("reconciliation", {}),
        "customer_scope": [
            {
                "customer": row.customer,
                "assigned_user": row.assigned_user,
                "recovery_account": row.name,
            }
            for row in accounts
        ],
    }

    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )

    document = frappe.get_doc({
        "doctype": DT,
        "company": result["company"],
        "currency": result["currency"],
        "forecast_date": today(),
        "from_date": result["from_date"],
        "to_date": result["to_date"],
        "generated_by": frappe.session.user,
        "generated_on": now_datetime(),
        "committed_amount": result["summary"]["committed"],
        "scheduled_amount": result["summary"]["scheduled"],
        "estimated_amount": result["summary"]["behavioral_estimate"],
        "projected_amount": result["summary"]["combined_projection"],
        "overdue_amount": result["summary"]["overdue_backlog"],
        "customer_count": len(accounts),
        "snapshot_payload": encoded,
        "snapshot_hash": fingerprint(encoded),
    })

    verify_snapshot(document)

    if preview:
        return {
            "status": "PREVIEW",
            "customer_count": len(accounts),
            "projected_amount": document.projected_amount,
            "snapshot_hash": document.snapshot_hash,
        }

    token = AUTHORIZED_SNAPSHOT.set(document)

    try:
        document.insert(ignore_permissions=True)
    finally:
        AUTHORIZED_SNAPSHOT.reset(token)

    return {
        "status": "CREATED",
        "snapshot": document.name,
        "projected_amount": document.projected_amount,
    }


@frappe.whitelist(methods=["POST"])
@company_endpoint(capability='manage_settings')
def save_forecast_snapshot(days=None, company=None):

    return create_snapshot(
        get_settings(),
        days=days,
    )


@frappe.whitelist()
@company_endpoint(capability='manage_settings')
@scoped_read
def list_forecast_snapshots(company=None):

    settings = get_settings()

    management_access(settings)

    from payment_recovery.forecasting.access import require_full_company
    require_full_company(settings)

    if not settings.get("enable_forecast_snapshots"):
        return {"status": "DISABLED"}

    return frappe.get_list(
        DT,
        filters={"company": settings.company},
        fields=[
            "name", "forecast_date", "from_date",
            "to_date", "projected_amount",
            "committed_amount", "estimated_amount",
            "generated_on", "customer_count",
        ],
        order_by="generated_on desc",
        limit_page_length=100,
    )


@frappe.whitelist()
@company_endpoint(capability='manage_settings')
@scoped_read
def evaluate_snapshot(name, company=None):

    settings = get_settings()

    management_access(settings)

    from payment_recovery.forecasting.access import require_full_company
    require_full_company(settings)

    if not settings.get("enable_forecast_snapshots"):
        return {"status": "DISABLED"}

    doc = frappe.get_doc(DT, name)

    doc.check_permission("read")

    if doc.company != settings.company:
        frappe.throw("Company mismatch.", frappe.PermissionError)

    payload = verify_snapshot(doc)

    allowed = {
        row.customer
        for row in permitted_accounts(settings)
    }

    customers = {
        row["customer"]
        for row in payload["customer_scope"]
    }

    if not customers.issubset(allowed):
        frappe.throw(
            "Snapshot customer scope is no longer accessible.",
            frappe.PermissionError,
        )

    receipts = actual_receipts(
        settings,
        sorted(customers),
        getdate(doc.from_date),
        getdate(doc.to_date),
    )

    actual = sum(
        (money(row["amount"]) for row in receipts),
        ZERO,
    )

    projected = money(doc.projected_amount)

    completed = getdate(today()) > getdate(doc.to_date)

    # Phase 5 balance-capped forecast accuracy

    reconciliation = payload.get("reconciliation") or {}

    capped_value = reconciliation.get(
        "balance_capped_projection"
    )

    capped = (
        money(capped_value)
        if capped_value is not None
        else None
    )

    return {
        "snapshot": doc.name,
        "currency": doc.currency,
        "projected": float(projected),
        "balance_capped_projection": (
            float(capped)
            if capped is not None else None
        ),
        "capped_forecast_error": (
            float(actual - capped)
            if completed and capped is not None
            else None
        ),
        "actual": float(actual),
        "period_completed": completed,
        "forecast_error": (
            float(actual - projected)
            if completed else None
        ),
        "absolute_error": (
            float(abs(actual - projected))
            if completed else None
        ),
        "realization_percent": (
            round(float(actual / projected * 100), 2)
            if projected else None
        ),
        "accounting_writes": 0,
    }
