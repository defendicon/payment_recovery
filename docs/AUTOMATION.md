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

<!-- PHASE4_V2_DOCUMENTATION -->
## Advanced scheduler configuration

Advanced scheduler entry points:

- payment_recovery.commitments.generation.scheduled_installment_cycle
- payment_recovery.commitments.matching_scheduler.scheduled_matching_cycle

Installment generation is scheduled every fifteen minutes.
Advanced matching is scheduled at minutes 5, 20, 35 and 50.

Schedulers enqueue account- or agreement-specific background jobs.
Job identifiers support deduplication.

Configure an eligible enabled System User with the required
automation, financial and account access capabilities.
Administrator and Guest are not eligible configured scheduler actors.

Feature activation and scheduler registration are separate.
A registered scheduler must still honor its activation settings.

Matching reconciles existing allocations before attempting new
matching. Invalid financial state may require operator review.

Existing legacy matching and advanced matching must not run together.

Actual RQ execution was verified with advanced features disabled.
Enabled scheduler financial reconciliation was verified directly
inside a rollback-only database transaction.

Enabled financial processing through an independent RQ transaction
remains an outstanding staging verification requirement.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## UI consolidation boundary

The UI consolidation does not activate schedulers, automatic
matching or advanced recovery features.

Feature availability remains separate from activation.
Continue using existing automation safety requirements.

<!-- PHASE5_HARDENING -->
## Forecast and retention jobs

Forecast cron `15 2 * * *` calls `payment_recovery.forecasting.scheduler.scheduled_forecast_cycle`; retention cron `15 3 * * *` calls `payment_recovery.forecasting.retention.scheduled_retention_cycle`. Existing jobs remain registered. Both honor app/forecast/snapshot flags plus their independent activation flag. Retention is bounded at 100 completed expired snapshots and creates transactional durable audit evidence. See [dependencies, timezone and retries](FORECASTING.md). Enabled jobs must be tested only in isolation.

## Phase 6 communication scheduler (released)

`payment_recovery.communication.automation.scheduled_communication_cycle` is
registered every 15 minutes. Policy Enabled plus separate event/external/internal/
escalation flags gate each path; defaults are OFF. A site Redis lock prevents cycle
overlap. Cursor selection is bounded to 20 accounts and 20 active rules of each
kind; overflow is explicit. Queue/reminder batches are at most 50. Contacts,
consent, source events and recipients are rechecked under account locks.

The outbox commits Sending before transport, records acceptance separately from
delivery, retries only explicit rejection with bounded backoff, and holds uncertain
or abandoned claims as Unknown. Do not wrap transport in whole-job replay. Internal
ToDos contain generic review instructions and invoke no mail/assignment helper.
The only available provider is an isolated network-free mock. See
[communication operations](COMMUNICATIONS.md) for flags and failure handling.

Phase 7 analytics adds no scheduler, scheduled export, background report delivery,
cache refresh job or external transport. Native Script Reports run on demand with
fresh authorization. Existing recovery/credit/forecast/communication flags and jobs
are retained; report availability does not authorize activation. Prepared reports
remain disabled for all four analytics reports. See [Analytics](ANALYTICS.md).
