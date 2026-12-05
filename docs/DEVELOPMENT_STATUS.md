# Development status

Updated 2026-12-05. Phase 5 implementation commit: `a52af43`, synchronized with
origin/main. Earlier baselines: UI consolidation `bfaa53c`, Phase 4 V2 `ec7c893`.

`[███████░░░] 70%` — Phases 1–7 released; Phase 8 in development;
Phases 9–10 follow in order. Ten equal release gates determine progress. Prior phase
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

## Phase 6 release and exact continuation

Phase 6 implementation `f06cae7` is synchronized with `origin/main`, deployed and
verified. Release evidence is recorded by this documentation checkpoint. No
production communication policy or feature activation has occurred.

Implemented: approved multilingual plain-text templates with latest-editor
separation; encrypted native-contact consent/opt-out; manual preview/draft/compose/
acknowledgment/cancellation; scoped native read/write/share/export protection;
communication dashboard with customer/status/channel filters and native/embedded
navigation; independent escalation rules/lifecycle/audit and reusable reminders.
New outbox claims commit before provider transport; explicit rejection has bounded
backoff, unknown/abandoned claims never automatically resend. Source-derived event
rules and a bounded 15-minute scheduler have independent OFF-by-default flags.
Signed callbacks authenticate exact bytes and persist immutable nonce/body hashes.
Only an isolated network-free Mock adapter exists; live delivery is unavailable.

Verified this continuation:

- 77 site-free Python tests and 26 Node tests PASS; changed JS syntax/diff checks PASS.
- Eleven rollback communication DB cases PASS, now with unique per-case customers:
  approval/consent/native guards/manual states/stale contact and template, escalation
  lifecycle, actual promise date and follow-up/priority conditions, normally approved/generated
  recurring installments, real risk-register threshold/age/resolution and invalid
  provider activation rejection.
- Twelve real committed outbox cases PASS, including late finalization after disable,
  callback before finalization, task reuse, latest-editor approval denial, cancel,
  20+1 source batching past existing identities and disabled native customer suppression.
  Six accounting tables' complete contents hash identically before/after the suite.
- Five real independent-session races PASS: draft identity, exactly one adapter
  invocation, durable signed callback replay and source-event queue identity.
- Seven authenticated/guest HTTP cases PASS: partial/native/assigned role scopes,
  immutable CRUD/export/share, scoped Contact read/consent, legacy-share denial
  including Contact lists, POST-only/disabled delivery and actual raw signed JSON
  callback/replay/invalid-signature rejection over loopback.
- Dedicated forked RQ / Frappe execute_job PASS for real scheduler persistence and
  repeated-cycle exact message attempt/audit counts, plus real source selection,
  internal-only task delivery, independent escalation opening and reminder-clock
  deduplication. Only the dedicated synthetic queue is consumed.
- Populated Chromium PASS for center/customer/consent/template preview/draft form,
  filters/mobile/native account and commitment context, manual escalation and
  acknowledgment/resolution, disabled policy and read-only auditor center/forms;
  no page errors/unexpected HTTP failures or external composer.
- Four complete isolated Phase 6 migrations PASS with raw existing settings and
  six full accounting tables unchanged; four communication indexes replayed. A
  second fresh private Frappe/ERPNext/app site installs successfully, with ten new
  models, Cron, narrow Contact role and default retention; all seven real forecast
  schema flags OFF, no communication policy and no customer recovery accounts.
- Fresh Phase 5 nine-case integration/prior-phase allocation/reversal regression PASS.

Real fixes found during QA: the draft dialog now selects an initial template;
private web required a reload to import newly registered Python hooks; dedicated
Contact legacy shares could wrap native list conditions and now fail closed; and
Frappe JSON form parsing drops query arguments, so the raw callback explicitly
reads the configuration binding from the URL. Race probes use raw Redis counters,
and event fixtures use unique template content to avoid previous immutable daily
identities. HTTP receivable fixtures use standard cancellation at teardown.

Production release gates PASS:

- Supported current database/public/private/config backup fully decompressed,
  every regular tar file read, six financial schemas and exact config copy checked;
  private artifact hashes saved. Canonical source archive preserved privately.
- One selected production migration, app build and cache clear pass. Web and
  scheduler restart pass; both RQ parents receive one warm TERM and restart after
  draining, with no force-kill or grouped web outage. All seven processes RUNNING;
  Python web/short/long/scheduler PIDs refreshed; Redis/Socket.IO remain running.
- Six full accounting hashes, all owner settings and seven OFF forecast flags
  match baseline. Only last_sync/modified advance through the normal existing
  scheduler, with matching completed RQ evidence; no enabled job was invoked by QA.
- User-only Has Role contents match a hash derived from the verified backup; the
  complete original role-table hash is first reproduced to validate parsing.
  Non-user role metadata changes are exactly the new communication Page roles.
- Every prior effective/custom Contact permission is preserved; only the narrow
  Master Reader read/select row is added. Ten models, four new/nine old lookup
  indexes and 15-minute Cron verified. No communication policy exists; center and
  job return DISABLED. Guest access denied. Nginx ping and all four relevant public
  assets match source (three versioned); new public file readability corrected.

Phase 6 release is closed. Phase 7 release evidence and next actions follow below.

Private QA logs/checkpoint carry exact commands and infrastructure; no production
identifiers, credentials or private artifacts belong in tracked docs. No external
input blocker and no COMPLETE/NEEDS_INPUT marker. Safe implementation remains.


## Phase 7 released — exact continuation

Implementation `e34c7bb` is synchronized with origin/main and deployed. This
checkpoint records release evidence. Progress `[███████░░░] 70%`.

Delivered four native reports and workspace shortcuts:

- Collections: native qualifying cash receipts, historical officer evidence,
  payment modes and confirmed-purpose partitions/residuals; no double cash.
- Portfolio: native ERPNext aging on the configured account and posting cutoff,
  separate gross/credit/net/positive aging, current follow-up workload/pipeline.
- Operations: promises, integrity-checked recurring performance, validated advances,
  allocation/reversal, current effective credit and separate decision history,
  persistent risk/review and message acknowledgment/escalation SLA.
- Forecast Analytics: calendar targets/historical attribution, immutable observations,
  gross/capped/completed error and discrepancy measures, without summed cash.

All reads retain current native company/customer/source/document/export scope.
Execution-local account identity memoization is discarded on return/error; mutation
callers remain uncached. Preloaded recurring children never replace locking writes.
Current credit checks complete native ledger/order/delivery/billing/approval sources
and fields before existing ERPNext exposure calculations; today only, 100-account
cap. Missing approved limits remain unknown. Private reasons/bodies are omitted.
No new scheduler, shared result cache, transport or feature activation is introduced.

Verified release gates:

- 103 site-free Python and 26 Node tests PASS; JS syntax and diff checks pass.
- 16 guarded isolated analytics DB cases PASS. Real receipts/cancellation, native
  aging 1,000/75/net 925, journal credit exposure, standard order/delivery/invoice
  billing without double counting, hold/release/temp expiry, hidden source/field
  denial, recurrence/advance/reversal, targets/completed snapshots and six full
  accounting hashes. Reporting writes no accounting records.
- 250-promise report: 633 queries/about 0.3s, full 500 total and 50-row page;
  <1,000-query/<5s gate, assignment/user revocation between runs and nested/error
  memo cleanup pass. This does not certify every source at maximum capacity.
- Five loopback HTTP cases PASS for all report/source roles, partial customer/
  cross-company/Guest/export denial and user revocation. Earlier forecasting
  HTTP regressions also passed. No credentials are logged.
- Chromium PASS workspace shortcut navigation, all four native reports and all
  operation selectors, populated journal/credit/aging/promise/pipeline, grouping
  and mobile, with no page errors or unexpected HTTP failures.
- Final four supported isolated migrations PASS across original and fresh Phase 6
  namespaces, with complete raw settings and six financial hashes unchanged.
  Separate genuinely fresh Phase 7 Frappe/ERPNext/app install PASS; reports, models,
  indices/Cron/Contact rights/default retention correct, no accounts/policy and all
  seven actual forecast flags OFF. No production copy.
- Supported current production database/public/private/config backup verified by
  full gzip decompression, all tar regular files read, six financial schemas and
  exact config bytes. Canonical source archive retained privately.
- Selected production migration/build/cache clear pass. Web/scheduler restart and
  one warm TERM per RQ parent refresh PIDs after graceful drain; all seven processes
  RUNNING. No worker force-kill or grouped web outage.
- Production read-only gates pass: six accounting contents, owner settings, User
  roles and existing Contact permissions unchanged; only four Report role metadata
  sets added. Native reports/indices correct. Seven forecast flags remain OFF,
  communication policy absent and APIs disabled. Only normal last_sync/modified
  advance, proven within an independently scheduled finished legacy RQ cycle.
- Nginx ping/Guest denial and four public assets (three versioned) match source.
  No enabled production tests, retention/deletion/concurrency tests or real sends.

Real QA fixes: server-date report defaults, repeated synthetic target-date collision,
28,101-query scope rescan reduced to 633, and explicit Journal Entry table permlevel
checks because Frappe omits Table fields from scalar field lists. Latest DB/HTTP/
workspace browser retests include the Journal fix.

Mandatory docs, metric definitions, limitations/roadmap and confidentiality review
are complete. Provider delivery, maximum-volume performance and prior-phase broader
compatibility limits remain explicit; release is not unrestricted certification.

NEXT: synchronize this release-evidence checkpoint, then begin Phase 8's complete
single-company dependency audit and company-scoped configuration design. Preserve
owner Single settings, default single-company API behavior, financial records and
all activation states. Multi-company changes require same-customer/two-company
fixtures, native/API/report/export/job isolation, separate currency totals and their
own full release gate before Phase 9. Private QA checkpoint carries exact commands.
No external input blocker; no COMPLETE/NEEDS_INPUT marker. Safe work remains.

## Phase 8 released — exact continuation

`[████████░░] 80%`. Phases1–8 released; prior release boundary `1d71661`.
Phase8 implementation `8dbd367` is committed and synchronized; local/origin/live
remote IDs match. Selected production migration/build/cache and graceful reload pass.
No feature activation or enabled production test has occurred.

Delivered:

- Authoritative default Single plus additional-company settings with OFF defaults,
  exact native account/currency binding and no owner-value copying.
- Execution-local authorized company contexts, explicit operational API arguments,
  native list/direct/reference/share/export scopes and user/company identity memos
  confined to read-only execution. Signed callbacks/outbox select their own company.
- Seven independently locked company job transaction boundaries, isolated failures,
  sanitized durable failure evidence, source-bound durable child jobs and bounded
  transaction-owner conflict retry. No communication transport replay.
- Immutable native account company/customer/key and composite pair uniqueness.
  Migration preflight stops on duplicate/incomplete identities without repair;
  legacy keys/history are unchanged. New absent keys use a bounded structured digest.
- Company selectors in Forecast/Customer360/Recovery/Credit/Advanced/Assignment/
  Communication centers. Customer360 binds all embedded panels/ledger/aging/export;
  company/page changes invalidate requests/dialogs/cleanup, and cached figures clear
  before metadata reauthorization. Navigation/settings retain selected company.
- Consolidated native collections/portfolio/commitments, all-company authorization,
  separate currency summaries and native export checks; no FX/grand total.
- Native initial Single setup remains reachable only with management/native write
  rights when no default exists. Additional-only Desk boot does not expose default
  settings; forged saves and legacy shares still fail closed.

Final verified isolated gates:

- Python127, Node33, changed-JS syntax/compileall/diff checks PASS.
- Sequential DB84 cases PASS: configuration10, identity4, operational scope13,
  company jobs5, consolidated4, forecasting9, analytics16, communication11, outbox12.
  Full owner/settings/account/history/six financial contents checked as applicable;
  standard allocation/cancellation/reversal, retention atomicity/cutoff/batch pass.
  Analytics250promises:970SQL/0.373s, below1000-query/5s gate.
- True independent races15 PASS: identity2, configuration2, company jobs3, forecast8.
  Separate native/raw different-key writers leave exactly one company/customer pair.
- Three actual dedicated forked RQ modules PASS: company work, forecast/retention,
  communication/internal tasks; explicit company, wrapped conflict retry, durable
  separate-currency persistence, dedup and restored flags. No general queue worker.
- Authenticated HTTP29 PASS: configuration3, company scope7, forecast7, analytics5,
  communication7. Native/API/report/export/Guest/disabled/legacy-share/revocation
  and unauthorized-default denial remain active.
- Final Chromium driver PASS Administrator and additional-only real-session user:
  Forecast/consolidated, same-customer/two-company Customer360, delayed stale profile,
  cached-return reauthorization, explicit ledger/aging/embedded panels, all standalone
  center company requests/mobile/settings/configuration navigation. Zero JS or
  unexpected HTTP errors. Initial-setup UI uses synthetic metadata without saves;
  genuine empty-registry server/native write rights verified on the fresh site.
  Temporary flags restored; named browser user disabled in finally.
- Four final supported migrations PASS across original QA and retained prior fresh
  site. Full owner/company settings/account/history/six financial hashes unchanged;
  exact pair constraint, five reports/configuration Page/seven jobs and no legacy
  registrations; source Workspace bytes unchanged using guarded metadata imports.
- Genuinely fresh final-source Frappe/ERPNext/app install PASS in a new namespace:
  five reports, configuration Page, exact pair uniqueness, zero accounts/configs/
  policies/financial records, seven jobs DISABLED, seven forecast flags OFF and
  retention365. Initial Single access/setup metadata correct; scheduler paused.

Native Data Import review: all28 standalone recovery models disallow import; the
actual installed Data Import controller gate PASS for Administrator
and a named manager (one case/56 protected model-actor combinations) without parsing/importing rows or committing business data.
Known limits remain: provider delivery is mock-only/unactivated; no FX; no complete
certification of maximum-volume/native-source combinations or privileged raw SQL.
Prior standard journal receivable coverage does not claim general journal cash matching.

Production read-only baseline preserves full owner settings, six financial contents,
existing accounts/keys/history, User roles and Contact rights; no identity duplicates/
incomplete records, forecasts OFF. Current supported DB/public/private/config backup
VERIFIED by full SQL gzip decompression, six schemas, all regular tar files read and
exact config bytes. No enabled/deletion/concurrency production tests or real sends.
Final docs/confidentiality review and canonical committed source archive verified;
all intended existing changes preserved. Implementation Git synchronization verified.

Production release gates PASS: selected supported migration/build/cache clear;
web/scheduler reload and warm worker drain, all seven processes RUNNING with
refreshed worker PIDs. Read-only preservation gate confirms full owner settings,
six financial contents, existing account keys/history, User roles and Contact rights
unchanged, exact identity constraint/seven new jobs/no old duplicates, no additional
configuration and forecast flags OFF. No operational timestamp differences required
an exception. Final loopback nginx ping/Guest denial and four assets (three
versioned) match deployed source. Private evidence retained; no real messages.

NEXT: implement Phase9 optional company/document/action enforcement with OFF
defaults, native validations preserved, current projected exposure, scoped approved
exceptions and auditable decisions. Phase9 requires isolated native/HTTP/browser/
concurrency/fresh/migration and full release gates before Phase10. No external
blocker; no markers.
