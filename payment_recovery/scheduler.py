from payment_recovery.configuration.jobs import company_lock_name
from payment_recovery.team_notifications import run_team_reminders

import frappe

from payment_recovery.recovery import (
    get_settings,
    sync_customer_balances,
)

from payment_recovery.payment_matching import (
    sync_commitments,
)

from payment_recovery.notifications import (
    get_recipient,
    build_reminder,
    send_reminder,
    sync_todo,
)


def run_recovery_cycle():

    settings = get_settings()

    if not settings.enabled:
        return {"status": "DISABLED"}

    with frappe.cache.lock(
        company_lock_name("payment_recovery_balance_sync"),
        timeout=600,
        blocking_timeout=1,
    ):

        try:

            settings = get_settings()

            if not settings.enabled:
                return {"status": "DISABLED"}

            balance_result = sync_customer_balances(
                dry_run=False
            )

            result = {
                "status": "SUCCESS",
                "balance_sync": {
                    k: v
                    for k, v in balance_result.items()
                    if k != "details"
                },
            }

            if settings.enable_payment_matching:

                matching = sync_commitments(
                    dry_run=False
                )

                result["payment_matching"] = {
                    k: v
                    for k, v in matching.items()
                    if k != "details"
                }

            # Multi-Officer Recovery Automation
            if settings.enable_notifications or settings.enable_todo:
                team_result = run_team_reminders(
                    dry_run=False
                )
                if team_result["status"] != "SUCCESS":
                    frappe.throw(
                        "Team recovery cycle failed."
                    )
                result["team_notifications"] = {
                    key: value
                    for key, value in team_result.items()
                    if key not in ("recipients", "stale_tasks")
                }
                result["team_notifications"]["recipients"] = [
                    {
                        key: value
                        for key, value in row.items()
                        if key != "account_names"
                    }
                    for row in team_result["recipients"]
                ]

            frappe.db.commit()

            return result

        except Exception:

            frappe.db.rollback()
            raise
