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

    settings = frappe.get_single(
        "Payment Recovery Settings"
    )

    if not settings.enabled:
        return {"status": "DISABLED"}

    with frappe.cache.lock(
        "payment_recovery_balance_sync",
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

            if (
                settings.enable_notifications
                or settings.enable_todo
            ):

                user = get_recipient(settings)

                preview = build_reminder(
                    settings, user
                )

                if settings.enable_notifications:

                    result["notification"] = send_reminder(
                        settings,
                        preview,
                        dry_run=False,
                    )

                if settings.enable_todo:

                    result["todo"] = sync_todo(
                        settings,
                        preview,
                        dry_run=False,
                    )

            frappe.db.commit()

            return result

        except Exception:

            frappe.db.rollback()
            raise
