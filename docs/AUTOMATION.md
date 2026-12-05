# Automation and operations

| Job | Cron (site scheduler) | Function |
|---|---|---|
| Recovery | */15 * * * * | payment_recovery.configuration.jobs.scheduled_recovery_cycle |
| Credit | 5,20,35,50 * * * * | payment_recovery.configuration.jobs.scheduled_credit_cycle |
| Recurring installments | */15 * * * * | payment_recovery.configuration.jobs.scheduled_installment_cycle |
| Advanced matching | 5,20,35,50 * * * * | payment_recovery.configuration.jobs.scheduled_matching_cycle |
| Forecast snapshots | 15 2 * * * | payment_recovery.configuration.jobs.scheduled_forecast_cycle |
| Snapshot retention | 15 3 * * * | payment_recovery.configuration.jobs.scheduled_retention_cycle |
| Communication/escalation | */15 * * * * | payment_recovery.configuration.jobs.scheduled_communication_cycle |

Recovery sync refreshes balances, optionally runs legacy matching and generates scoped reminders/ToDos. Credit cycle independently controls risk-register sync, aging assessment and alerts. Locks serialize relevant stages; transactions commit or roll back at the owning stage/cycle. Scheduler availability and worker delays affect timing.

Settings independently control recovery enabled, notifications, ToDo, payment matching, credit automation, credit register, credit notifications, credit ToDo and aging risk. Keep matching off until an owner-approved activation; never combine legacy and advanced matching. Choose authorized management recipients and verify officer assignment. Notifications are in-app; outgoing email delivery depends on site configuration and is not guaranteed. WhatsApp is manual, not an automatic sender.

## Safe diagnostics
In a bench console under an authorized administrator, call `sync_customer_balances(dry_run=True)` from `payment_recovery.recovery` and `run_credit_cycle(dry_run=True)` from `payment_recovery.credit.scheduler`. Inspect returned status, errors and aging coverage, then roll back. Do not call APPLY casually. Recovery scheduler itself is an applying job, not a preview.

Check last detection times, Scheduled Job Log, worker logs and risk counts. A stale record remains in history. A fresh timestamp alone does not establish successful full assessment. Disable the relevant feature in Settings if a problem appears; disabling does not delete records.

Unsupported native Currency/amount-field precision fails closed for financial
processing. Company dispatchers roll back the failed company unit and report its
failure while independent companies can continue. No flag or native accounting
setting changes automatically. An operator should keep affected features OFF and
review compatibility; repeated job retries do not resolve a precision mismatch.

<!-- PHASE4_V2_DOCUMENTATION -->
## Advanced scheduler configuration

Advanced scheduler entry points:

- payment_recovery.configuration.jobs.scheduled_installment_cycle
- payment_recovery.configuration.jobs.scheduled_matching_cycle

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

Forecast cron `15 2 * * *` calls `payment_recovery.configuration.jobs.scheduled_forecast_cycle`; retention cron `15 3 * * *` calls `payment_recovery.configuration.jobs.scheduled_retention_cycle`. These company dispatchers replace legacy registrations while preserving frequencies. Both honor app/forecast/snapshot flags plus their independent activation flag. Retention is bounded at 100 completed expired snapshots and creates transactional durable audit evidence. See [dependencies, timezone and retries](FORECASTING.md). Enabled jobs must be tested only in isolation.

## Phase 6 communication scheduler (released)

`payment_recovery.configuration.jobs.scheduled_communication_cycle` is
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

## Phase 8 company automation — released

Existing frequencies are preserved. Seven registered methods now live in
`payment_recovery.configuration.jobs`: `scheduled_recovery_cycle`,
`scheduled_credit_cycle`, `scheduled_installment_cycle`, `scheduled_matching_cycle`,
`scheduled_forecast_cycle`, `scheduled_retention_cycle`, and
`scheduled_communication_cycle`. Supported migration replaces legacy registrations;
verify there is only one method for each schedule, never both old and new paths.

Only Administrator scheduler context can enumerate configurations. Each company owns
an isolated transaction boundary and site/company/job lock. Existing explicit credit
stage/outbox commits stay durable. Failure rolls back pending work and separately
commits sanitized error evidence. Other companies continue with PARTIAL_FAILURE in the
result; a one-company failure propagates to RQ. Empty/unconfigured sites are DISABLED.
Validators and business services never perform surprise transaction retries/commits.

Installment/matching child jobs explicitly carry company; old queued jobs resolve the
stored source identity and reject mismatching company arguments/context. Named scheduler
users still require their native permissions. Their bounded whole-transaction retry
rebuilds documents after conflicts; generation/allocation/lifecycle preserve conflicts
instead of masking destroyed savepoints. Communication cycles never replay transport;
outbox claims/callbacks retain their own policy/account-company settings.

Every new configuration activation flag defaults OFF. Company DB/race/dedicated RQ and
migration tests are private synthetic checks, not permission to activate production.
Native account creation now uses a bounded structured-pair digest for new keys;
existing keys remain unchanged. Composite uniqueness also protects simultaneous
writers with different keys. Documented Phase8 reference/security/release gates
pass; activation remains a separate owner decision.

## Phase 9 sales hooks released

There is no new sales scheduler or transport. Policy checks execute synchronously
in native submit/update/status-reopen transactions, including named-user RQ callers.
A caller must fully roll back rejected operations; a savepoint cannot finalize
rejection evidence or refresh a stale transaction. Query conflicts require owner
rollback and a freshly rebuilt transaction; never replay an unknown network outcome.
Modes default OFF. No production policy or activation is introduced.


## Phase10 assessment health (unreleased)

Aging writes current health and risk transitions atomically. Source conflict errors
reach the transaction owner. A failed whole credit aging stage is rolled back;
only sanitized failure health is committed before any independent alerts. If health
cannot be persisted, the cycle fails. Missing/failed/review/superseded health and
stale detection are excluded from alert amounts; retained risks are not resolved.
Management review ToDos remain open when aging evidence is unavailable. Partial
credit-stage/company outcomes propagate as PARTIAL_FAILURE. Preview writes no
health; schema installation creates no successful assessment or activation.
