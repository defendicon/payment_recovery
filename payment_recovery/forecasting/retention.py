"""Controlled retention of completed forecast snapshots."""

from contextvars import ContextVar
from uuid import uuid4

from payment_recovery.configuration.scope import company_endpoint
from payment_recovery.security.read_scope import scoped_read
import frappe

from frappe.utils import today, add_days

from payment_recovery.recovery import get_settings
from payment_recovery.forecasting.transactions import retry_job_transaction

from payment_recovery.forecasting.access import (
    require_full_company,
)

DT = "Recovery Forecast Snapshot"

AUTHORIZED_RETENTION = ContextVar(
    "authorized_forecast_retention",
    default=None,
)


def retention_enabled(settings):

    return all([
        settings.get("enabled"),
        settings.get("enable_forecasting"),
        settings.get("enable_forecast_snapshots"),
        settings.get("enable_forecast_retention"),
    ])


def retention_days(settings):
    from payment_recovery.forecasting.settings import _integer

    value = settings.get("forecast_retention_days")
    if value is None or value == "":
        return 365
    return _integer(value, "Snapshot Retention Days", 90, 3650)


def run_retention(dry_run=True):

    if type(dry_run) is not bool:
        frappe.throw("Invalid retention dry-run option.")

    settings = get_settings()

    require_full_company(settings)

    if not dry_run and not retention_enabled(settings):
        return {"status": "DISABLED"}

    days = retention_days(settings)

    cutoff = add_days(today(), -days)

    if not dry_run:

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

    filters = {
        "company": settings.company,
        "forecast_date": ["<", cutoff],
        "to_date": ["<", today()],
    }

    candidates = frappe.get_all(
        DT,
        filters=filters,
        fields=[
            "name",
            "forecast_date",
            "to_date",
        ],
        order_by="forecast_date asc, name asc",
        limit_page_length=100,
    )

    deleted = []

    if not dry_run:

        from payment_recovery.forecasting.snapshots import (
            verify_snapshot,
        )

        from payment_recovery.forecasting.retention_audit import record_deletion

        # A caught exception must not leave deletion without audit, or audit
        # without deletion. The caller owns commit; this service never commits.
        savepoint = "forecast_retention_" + uuid4().hex
        frappe.db.savepoint(savepoint)

        try:
            for row in candidates:

                doc = frappe.get_doc(DT, row.name)

                verify_snapshot(doc)

                token = AUTHORIZED_RETENTION.set(doc.name)

                try:
                    record_deletion(doc, cutoff, days)

                    frappe.delete_doc(
                        DT,
                        doc.name,
                        ignore_permissions=True,
                    )

                    deleted.append(doc.name)

                finally:
                    AUTHORIZED_RETENTION.reset(token)

        except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
            # Deadlocks may destroy every savepoint. The transaction owner
            # must roll back/restart; do not replace the retryable exception.
            raise

        except Exception:
            frappe.db.rollback(save_point=savepoint)
            raise

    if deleted:

        frappe.logger(
            "payment_recovery",
            allow_site=True
        ).info({
            "event": "forecast_snapshot_retention",
            "company": settings.company,
            "retention_days": days,
            "deleted_snapshots": deleted,
        })

    return {
        "status": "PREVIEW" if dry_run else "SUCCESS",
        "retention_enabled": retention_enabled(settings),
        "retention_days": days,
        "cutoff": str(cutoff),
        "eligible_in_batch": len(candidates),
        "deleted": len(deleted),
        "deleted_snapshots": deleted,
        "accounting_writes": 0,
    }


@frappe.whitelist()
@company_endpoint(capability='manage_settings')
@scoped_read
def get_retention_preview(company=None):

    return run_retention(dry_run=True)


@retry_job_transaction
def scheduled_retention_cycle():

    settings = get_settings()

    if not retention_enabled(settings):
        return {"status": "DISABLED"}

    if frappe.session.user != "Administrator":

        frappe.throw(
            "Retention requires scheduler context.",
            frappe.PermissionError,
        )

    return run_retention(dry_run=False)
