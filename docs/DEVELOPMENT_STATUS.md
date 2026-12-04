# Development status

Updated 2026-12-04. Baseline source: `bfaa53c` (UI consolidation), preceded by Phase 4 V2 `ec7c893`.

Progress is measured by ten equal phase release gates, not by files or lines changed.

`[████░░░░░░] 40%` — Phases 1–4 implemented baseline; Phase 5 verification pending; Phases 6–10 planned. Prior phase limitations remain documented; this is not an independent certification of those releases.

## Current implementation

Phase 5 includes forecasts, behavioral heuristics, recovery plans, targets, historical attribution/baselines, immutable snapshots, reconciliation, evaluation, retention preview and scheduler registration. Current hardening adds transactional durable retention evidence, strict settings validation, idempotent default persistence, guarded append-only assignment logs, permission fixes and unified scheduler deduplication. See [forecast guide](FORECASTING.md).

A private source checkpoint preserves all pre-existing dirty/untracked work. The private master handover contains production observations and must not be published. Production accounting writes, feature activation and external communications are outside the development work.

## Verification ledger

- Continuation verification: 63 site-free Python tests and 26 Node regressions pass (scheduler transaction retries and bounded snapshot request retries included).
- Eight real independent-session MariaDB races pass with bounded whole-transaction restart on wrapped conflicts: overlapping/adjacent targets, concurrent updates/reactivation, manual/manual and manual/scheduled snapshots, fresh assignment-baseline deduplication and baseline versus reassignment with continuous history and conservative same-day attribution.
- Nine isolated database integration tests pass, including known submitted synthetic receipts at inclusive boundaries, exclusion outside the period, standard receipt cancellation, gross versus live-ledger-capped errors, calendar-prorated customer target achievement with known receipts, and full-field Payment Entry/GL/Payment Ledger checksums around evaluations. Real retention tests cover strict cutoff, 100-row batches, durable audit, retry and corrupted storage rejection. Prior-phase compatibility now verifies standard journal receivable, authorized promise creation, partial allocation/duplicate rejection, receipt cancellation, idempotent recovery reversal and forecast totals with unchanged accounting checksums.
- Legitimate isolated ERP setup wizard completed. Real loopback Chromium checks pass for Forecast Center horizon/plan/targets/performance/history/retention preview/mobile visibility and Customer 360 embedded forecast; no JavaScript page errors. Populated synthetic journal/promise/target fixtures, snapshot save/duplicate/history evaluation and Customer 360 switching also pass.
- Real forked RQ verification passes: enabled job persistence, unified duplicate result, injected wrapped conflict, full-transaction retry and committed retention deletion/audit. Installed Frappe wraps SQL conflicts and its recursive retry cleanup has a job-local lifecycle defect; app scheduler entry points now bound their own full-transaction retries without changing framework or database isolation. Interactive services continue to propagate conflicts to the request owner.

- Seven authenticated HTTP tests pass across full/partial customer scope, officer, supervisor, auditor, no-role and disabled users, native list/direct/API/mutations/export/share, including a simulated legacy-share bypass attempt, cross-company creation/reference denial and a guessed missing ID. A private QA encryption-key bootstrap/cache race was resolved before trusting these results.
- Installed framework inspected: Frappe 16.53.0, ERPNext 16.52.1; no framework changes.
- Production flags read-only check repeated after continuation work: all seven effective forecasting flags remain OFF (their raw Single rows are absent; schema defaults resolve to zero). No production migration or feature activation performed.
- Site-free Python tests use synthetic identifiers and mocked persistence; they do not establish real database concurrency, native restricted HTTP access, accounting checksums or browser correctness.
- An isolated socket-only MariaDB/Redis environment was provisioned outside production bench sites. Fresh application schema, retention default 365, both registered cron jobs and two consecutive migrations were verified. The initial install exposed and corrected a Singles query ordering bug in the default patch; its hook was replayed successfully. It contains no production database copy and has no public web route.

## Remaining Phase 5 release gates

1. Two additional isolated migrations pass after current hardening. Final index replay, persisted 365-day default, unchanged QA forecasting flags and both Cron registrations pass. Focused prior-phase allocation/cancellation compatibility now passes; full historical workflow certification is not claimed.
2. Seven restricted HTTP cases now include cross-company/guessed references. Retain coverage during final permission review.
3. Review snapshot/assignment/retention transaction behavior and final source diff, including request retries and worker reload compatibility. Eight real races pass after correcting a deadlock cleanup bug that masked conflicts with missing-savepoint errors. Snapshot races now require exactly one fresh snapshot and one existing result. Three additional fresh baseline/reassignment stress runs pass after the fix; the original failure remains recorded as evidence for the regression.
4. Populated browser page-error and HTTP-failure checks pass (only the explicitly absent loopback Socket.IO service is excluded). Confirmation transitions are awaited. No claim of exhaustive accessibility coverage.
5. Reconcile documentation/test counts and review all tracked/untracked source for confidentiality, then cohesive Phase 5 commit and authorized GitHub synchronization. No production deployment has occurred; it requires verified backup and successful critical gates.

Do not mark Phase 5 released or advance Phase 6 until required gates pass. Continue safe independent hardening while environment issues are resolved. Next phases in order: communication/escalation, reports/analytics, multi-company, sales enforcement, final enterprise verification.

## Continuation checkpoint

Phase 5 remains verification pending, not released. No commit, push, production
migration or deployment was performed during this continuation. The private
source checkpoint and tmux handover retain the latest source and QA commands.
All enabled/deletion/concurrency/accounting-fixture tests ran on the isolated
synthetic site. Production access was limited to a read-only feature-flag check.

Next work: complete the final source/permission and Phase 1–4 compatibility
review, reconcile remaining older documentation claims with this ledger,
perform confidentiality-reviewed Phase 5 Git synchronization and the required
backup/deployment verification before claiming release. Continue Phase 6–10
in order once Phase 5 gates close. No external input blocker is declared.

Latest continuation: fetched origin; remote and local baseline remain `bfaa53c`.
Final permission/transaction review found no new Phase 5 failure. Nine isolated
integration cases and the 63 Python/26 Node suites pass. Older documentation
claims about absent suites/fresh install/forecast gates were reconciled.
Supported private production backup passed decompression/schema/file/config
verification. Direct supervisor access requires the deployment service account
privilege; noninteractive sudo supervisor status works and all bench processes
are running. Worker/web reload and deployment health remain release gates.
No production migration, flag changes or external sends have occurred.
