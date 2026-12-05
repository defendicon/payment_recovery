"""Automatic daily forecast snapshot generation."""

import frappe
from payment_recovery.configuration.jobs import company_lock_name
from frappe.utils import today, add_days, cint

from payment_recovery.recovery import get_settings
from payment_recovery.forecasting.transactions import retry_job_transaction
from payment_recovery.forecasting.snapshots import (
    create_snapshot,
)


def enabled(settings):

    return all([
        settings.get("enabled"),
        settings.get("enable_forecasting"),
        settings.get("enable_forecast_snapshots"),
        settings.get("enable_automatic_forecast"),
    ])


@retry_job_transaction
def scheduled_forecast_cycle():

    settings = get_settings()

    if not enabled(settings):
        return {"status": "DISABLED"}

    # Scheduled snapshots require management scope.
    # Never elevate an ordinary interactive user.

    if frappe.session.user != "Administrator":
        frappe.throw(
            "Automatic forecasting requires scheduler context.",
            frappe.PermissionError,
        )

    lock_name = (
        "payment_recovery_forecast:"
        + frappe.local.site
    )

    with frappe.cache.lock(
        company_lock_name(lock_name),
        timeout=1800,
        blocking_timeout=1,
    ):

        try:

            settings = get_settings()

            if not enabled(settings):
                return {"status": "DISABLED"}

            horizon = cint(
                settings.get("forecast_horizon") or 30
            )

            if horizon < 1 or horizon > 90:
                frappe.throw("Invalid forecast horizon.")

            # The snapshot service owns unified manual/scheduled deduplication
            # under the company transaction lock, including integrity checks.
            result = create_snapshot(
                settings,
                days=horizon,
                preview=False,
            )

            # Persist before releasing the scheduler lock.
            frappe.db.commit()

            return result

        except (frappe.QueryDeadlockError, frappe.QueryTimeoutError) as exc:
            # The entry-point decorator restarts this job transaction after
            # releasing the Redis lock. No nested service performs a retry.
            raise

        except Exception:

            frappe.db.rollback()

            frappe.log_error(
                title="Payment Recovery Forecast Scheduler",
                message=frappe.get_traceback(),
            )

            raise
