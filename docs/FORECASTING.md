# Forecasting, targets and snapshot retention

Phase 5 was released on 2026-12-04 at implementation commit `a52af43`. Availability does not activate any feature. Existing activation choices are preserved. See [development status](DEVELOPMENT_STATUS.md) for verified checks and pending gates.

## Financial definitions

A forecast covers today through today + horizon - 1 inclusive (1–90 days; default 30). Committed amounts are remaining active promises. Scheduled amounts are ungenerated recurring installments, excluding installments already represented by commitments. Overdue backlog is separate from projected incoming cash. Behavioral estimates use historical payment frequency, amount and recency (30–365 historical days; default 90); confidence is a heuristic, not a calibrated probability.

Gross projection combines promises and estimates. Reconciliation separately caps each customer's projection by live positive receivables and reports excess promises. It never amends historical commitments. Neither metric is an advance-adjusted net cash forecast.

Actual receipts mean submitted, non-opening Customer Receive Payment Entries in the configured company, from the configured receivable account, using positive base received amount and inclusive posting dates capped at today. Journals, credit notes and other ledger reductions are not silently treated as receipts. Company and receivable-account currencies must match.

## Roles and workflow

Open Recovery Forecast Center. Select a horizon and refresh Forecast or Recovery Plan. A recovery administrator or System Manager can preview while forecasting is disabled; ordinary recovery users see the disabled state. Customer 360 Recovery Actions provides only the selected permitted customer's forecast and relevant target achievement. Preview does not save records or change settings.

Recovery Targets are managed by recovery administrators/System Managers within native company and customer permissions. Choose Company, Officer or Customer scope, inclusive dates, positive amount and Active/Inactive status. Overlapping active targets in the same scope are rejected. Company/officer targets require full company recovery scope. Customer targets require that customer's recovery account. Company, officer and customer target amounts are separate views; adding them together would double-count objectives.

Targets use calendar-day proration. Historical receipt attribution requires assignment evidence; older unknown history and same-day ambiguity remain separate. A baseline starts now and never fabricates earlier officer assignments. Assignment logs are append-only and service-created.

## Immutable history

Snapshot generation requires management capability and full company recovery scope. Save Forecast stores a SHA-256 protected immutable payload and gross projection. New snapshots also carry capped reconciliation. Older snapshots without capped amounts return unknown for that metric. Same company/date/from-date/to-date returns the earliest existing snapshot, including manual versus scheduled requests; changing configuration during that day does not replace history.

Evaluation reports actual receipts, realization and completion state. Signed error (actual minus projected), absolute error and capped error are available only after the period ends. A zero projection has no realization percentage.

## Configuration and automation

The seven flags are independent preferences: enable_forecasting, enable_recurring_forecast, enable_behavioral_forecast, enable_recovery_targets, enable_forecast_snapshots, enable_automatic_forecast and enable_forecast_retention. Snapshot automation requires the app master flag, forecasting, snapshots and automatic forecasting all enabled. Retention requires the app master flag, forecasting, snapshots and retention all enabled. Turning forecasting or snapshots OFF therefore suspends retention too. No setting is silently activated by installation or migration.

Daily forecast cron is `15 2 * * *`; retention cron is `15 3 * * *`, using Frappe scheduler/site timezone semantics. Forecast jobs hold a site Redis lock, then use the snapshot service's company transaction lock and unified deduplication. Commit happens before Redis lock release; failure rolls back and logs an error. Confirmed database conflicts retry the complete scheduler transaction at most twice before surfacing failure. Interactive snapshot requests use bounded whole-request retries only for confirmed database conflicts. Company locking serializes overlapping target validation; see the verification ledger for independent-session results.

## Retention evidence

Retention days default to 365, valid 90–3650 whole days. An idempotent post-model-sync patch persists the default only for a missing/blank raw Single row and preserves explicit owner values. Zero is an invalid explicit value and must be reviewed, not silently replaced. All forecast day ranges and flags validate server-side on settings save.

Preview Retention never deletes. Destructive retention processes at most 100 snapshots ordered by forecast date/name, scoped to the configured company. Forecast date must be strictly earlier than the cutoff, and the forecast period must have ended before today. Each candidate's hash, metadata and scope are verified first.

Each deletion writes a Recovery Forecast Retention Event in the same transaction savepoint. Evidence includes snapshot ID/hash, company, forecast dates, actor, operation, cutoff, configured days, timestamp, reason and Deleted outcome; it excludes customer payloads. An audit failure or deletion failure rolls back the batch even if a caller catches the exception. The service never commits. Success evidence becomes durable only with the caller's transaction commit. Failed attempts create no false success evidence; inspect job/error logs. Snapshot ID uniqueness prevents duplicate success evidence. Events cannot be edited, deleted or shared through normal document operations, and snapshot retention never purges them. No automatic audit retention/deletion policy is implemented.

## Deployment and limitations

Do not enable features merely because unit tests pass. Deploy only after isolated fresh-install/upgrade, restricted HTTP/API/share/export, true concurrency, enabled scheduler/RQ and populated browser checks pass. Before production migration take and verify a current supported bench backup; build assets and restart the appropriate workers/web process after review. Preserve all flags. Never use production for destructive retention or commit-bearing job tests.
