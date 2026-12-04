# Development status

Updated 2026-12-04. Phase 5 implementation commit: `a52af43`, synchronized with
origin/main. Earlier baselines: UI consolidation `bfaa53c`, Phase 4 V2 `ec7c893`.

`[█████░░░░░] 50%` — Phases 1–5 released; Phase 6 implementation underway;
Phases 7–10 planned. Ten equal release gates determine progress. Prior phase
limitations remain explicit; this is not unrestricted product certification.

## Phase 5 release evidence

- 63 site-free Python tests and 26 Node regressions pass.
- Nine isolated database integration cases pass: scoped native CRUD, snapshot
  immutability/deduplication, known submitted/cancelled synthetic receipts,
  inclusive dates, completed/capped accuracy and calendar target proration,
  retention cutoff/100+1 batching/atomicity/tampering and durable audit.
- Prior-phase compatibility passes: standard journal receivable, authorized
  promise creation, partial purpose allocation, duplicate rejection, standard
  receipt cancellation, idempotent recovery reversal and forecast totals.
  Full-field accounting checksums stay unchanged around recovery operations.
- Eight real independent-session races pass, including overlapping/adjacent
  targets, update/reactivation, manual/manual and manual/scheduled snapshots,
  fresh assignment baseline deduplication and baseline versus reassignment.
  Three extra baseline/reassignment stress runs also passed during hardening.
- Real dedicated forked RQ verifies persistence, unified duplicate protection,
  injected wrapped conflict retry and committed retention with one durable audit.
- Seven authenticated loopback HTTP cases cover full/partial customer scopes,
  officer/supervisor/auditor/no-role/disabled users, native/API/list/mutation/
  export/share, legacy shares, cross-company references and guessed missing IDs.
- Populated Chromium checks pass for Forecast Center save/duplicate/evaluation,
  horizon/plan/targets/performance/history/retention/mobile and Customer 360
  customer switching. Zero page errors/unexpected HTTP failures; the isolated
  server's intentionally absent Socket.IO endpoint is excluded.
- Fresh isolated MariaDB installation and four repeated migrations verified;
  existing six financial indexes, three forecasting indexes, persisted default
  365, unchanged flags and both Cron registrations pass.
- Frappe 16.53.0 / ERPNext 16.52.1 inspected; framework code unchanged.

## Phase 5 deployment verification

- Supported current database/files/config backup verified privately by full
  decompression, SQL schema presence, archive reads and private hash manifest.
- One explicitly selected production site migrated successfully; app asset
  build/cache clear and web/short-worker/long-worker/scheduler reload passed.
  Workers drained gracefully. Web and short worker were started separately
  while the grouped reload waited for the long worker; all processes now RUNNING.
- Production HTTP ping and three nginx-served versioned shared assets match
  source bytes. Fresh imports and content-hashed hooks verified.
- Six production accounting table full-content hashes and existing settings
  match the private pre-migration baseline. Only the missing retention default
  is persisted. All seven effective forecasting flags remain OFF.
- Installed retention audit schema, nine index definitions and both Cron jobs
  verified. Forecast API and scheduler entry points return DISABLED; no enabled
  production automation, retention/deletion/concurrency tests, accounting writes
  or external messages were run.
- Source confidentiality review excluded private handovers, backups, credentials,
  logs and production observations. Local/remote implementation hashes match.

## Current Phase 6 work and exact next actions

Communication policy primitives are being implemented in `communication/`:
strict plain-text template placeholders, contact validation/masking, consent,
quiet hours/timezone/frequency suppression, explicit delivery transitions,
event identity and signed webhook verification. They have no hooks or activation
and are not a released communication service. Unit tests and remaining services
are required before claiming this phase implemented.

Next: complete pure-policy tests; implement scoped company policy/templates/
contact consent/message outbox/audit/escalation models and authorized services,
provider adapter contract, event selection, queue/retry/webhook replay storage,
manual actions/dashboard and independent escalation workflow. Test all with
synthetic data and mocked transports, then complete phase documentation and
release gates before Phase 7. Provider availability must be reported honestly.

The private tmux checkpoint contains QA commands, infrastructure and deployment
backup evidence. Production identifiers and confidential values stay private.
No COMPLETE or NEEDS_INPUT marker: safe implementation remains.
