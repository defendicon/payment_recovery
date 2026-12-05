from payment_recovery.configuration.jobs import company_lock_name
import frappe

from payment_recovery.recovery import get_settings

from payment_recovery.security.policies import can

from payment_recovery.credit.register import (
    LOCK_NAME as REGISTER_LOCK,
    sync_risk_register,
)

from payment_recovery.credit.alerts import (
    LOCK_NAME as ALERT_LOCK,
    get_management_recipient,
    run_credit_alerts,
)


# PR AGING SCHEDULER V1
from payment_recovery.credit.aging_sync import (
    sync_scheduled_aging,
)


CYCLE_LOCK = "payment_recovery_credit_cycle"


def execute_stage(lock_name, callback, dry_run):

    with frappe.cache.lock(
        company_lock_name(lock_name),
        timeout=600,
        blocking_timeout=1,
    ):

        try:

            result = callback(dry_run=dry_run)

            if dry_run:

                frappe.db.rollback()

            else:

                frappe.db.commit()

            return result

        except Exception:

            frappe.db.rollback()

            raise


def run_credit_cycle(dry_run=False):

    if type(dry_run) is not bool:

        frappe.throw("Invalid dry-run option.")

    initial = get_settings()

    if not initial.enable_credit_automation:

        return {
            "status": "DISABLED",
            "module": "Credit Risk Automation",
        }

    original_user = frappe.session.user

    with frappe.cache.lock(
        company_lock_name(CYCLE_LOCK),
        timeout=1200,
        blocking_timeout=1,
    ):

        try:

            settings = get_settings()

            if not settings.enable_credit_automation:

                return {"status": "DISABLED"}

            recipient = get_management_recipient(
                settings
            )

            if not can("manage_automation", recipient):

                frappe.throw(
                    "Credit automation requires an authorized "
                    "named management recipient."
                )

            frappe.set_user(recipient)

            result = {
                "status": "SUCCESS",
                "mode": (
                    "PREVIEW" if dry_run else "APPLY"
                ),
                "company": settings.company,
                "register": {"status": "DISABLED"},
                "alerts": {"status": "DISABLED"},
                "aging": {"status": "DISABLED"},
                "sales_blocking_enabled": False,
            }

            if settings.enable_credit_risk_register:

                register = execute_stage(
                    REGISTER_LOCK,
                    sync_risk_register,
                    dry_run,
                )

                result["register"] = {
                    key: value
                    for key, value in register.items()
                    if key != "actions"
                }

            # Reload settings after the previous
            # transaction has finished.

            settings = get_settings()

            if (
                settings.enable_credit_automation
                and settings.enable_credit_risk_register
                and settings.enable_aging_risk
            ):

                try:

                    result["aging"] = execute_stage(
                        REGISTER_LOCK,
                        sync_scheduled_aging,
                        dry_run,
                    )
                    if (result["aging"].get("errors")
                            or result["aging"].get("status") == "SCHEMA_NOT_READY"):
                        result["status"] = "PARTIAL_FAILURE"

                except Exception as exc:

                    if not dry_run:
                        # execute_stage already rolled back the failed business
                        # transaction. Persist only sanitized health before alerts.
                        from payment_recovery.credit import aging_health
                        from frappe.utils import now_datetime
                        aging_health.record(settings.company, None, 'FAILED', now_datetime(),
                                            error_type=type(exc).__name__)
                        frappe.db.commit()

                    result["status"] = "PARTIAL_FAILURE"
                    result["aging"] = {
                        "status": "FAILED",
                        "error_type": type(exc).__name__,
                    }

                    frappe.logger(
                        "payment_recovery"
                    ).error(
                        "Scheduled aging stage failed: "
                        + type(exc).__name__
                    )

            settings = get_settings()

            if (
                settings.enable_credit_automation
                and (
                    settings.enable_credit_notifications
                    or settings.enable_credit_todo
                )
            ):

                result["alerts"] = execute_stage(
                    ALERT_LOCK,
                    run_credit_alerts,
                    dry_run,
                )

            return result

        except Exception:

            frappe.db.rollback()

            frappe.log_error(
                title="Credit Risk Automation Failed",
                message=frappe.get_traceback(),
            )

            raise

        finally:

            frappe.set_user(original_user)


def scheduled_credit_cycle():

    return run_credit_cycle(
        dry_run=False
    )
