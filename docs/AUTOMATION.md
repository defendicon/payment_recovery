# Automation and operations

| Job | Cron (site scheduler) | Function |
|---|---|---|
| Recovery | */15 * * * * | payment_recovery.scheduler.run_recovery_cycle |
| Credit | 5,20,35,50 * * * * | payment_recovery.credit.scheduler.scheduled_credit_cycle |

Recovery sync refreshes balances, optionally runs legacy matching and generates scoped reminders/ToDos. Credit cycle independently controls risk-register sync, aging assessment and alerts. Locks serialize relevant stages; transactions commit or roll back at the owning stage/cycle. Scheduler availability and worker delays affect timing.

Settings independently control recovery enabled, notifications, ToDo, payment matching, credit automation, credit register, credit notifications, credit ToDo and aging risk. Keep matching off. Choose authorized management recipients and verify officer assignment. Notifications are in-app; outgoing email delivery depends on site configuration and is not guaranteed. WhatsApp is manual, not an automatic sender.

## Safe diagnostics
In a bench console under an authorized administrator, call `sync_customer_balances(dry_run=True)` from `payment_recovery.recovery` and `run_credit_cycle(dry_run=True)` from `payment_recovery.credit.scheduler`. Inspect returned status, errors and aging coverage, then roll back. Do not call APPLY casually. Recovery scheduler itself is an applying job, not a preview.

Check last detection times, Scheduled Job Log, worker logs and risk counts. A stale record remains in history. A fresh timestamp alone does not establish successful full assessment. Disable the relevant feature in Settings if a problem appears; disabling does not delete records.
