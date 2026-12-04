# Development status

Updated 2026-12-04. Phase 5 implementation commit: `a52af43`, synchronized with
origin/main. Earlier baselines: UI consolidation `bfaa53c`, Phase 4 V2 `ec7c893`.

`[██████░░░░] 60%` — Phases 1–6 released; Phase 7 implementation underway;
Phases 8–10 planned. Ten equal release gates determine progress. Prior phase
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

Next: implement Phase 7 reports/analytics against the complete master roadmap:
scoped filters, portfolio/aging/workload, real receipts/targets/historical attribution,
commitment/recurrence/allocation/advance/reversal/reviews, credit risk, forecast
accuracy/trends, communication/SLA metrics, authorized drill-down/export and bounded
performance tests. Keep multi-company architecture for Phase 8 and sales enforcement
for Phase 9, then final enterprise Phase 10. Each phase retains its own full release
gate and owner-controlled activation. Do not write COMPLETE from the current state.

Private QA logs/checkpoint carry exact commands and infrastructure; no production
identifiers, credentials or private artifacts belong in tracked docs. No external
input blocker and no COMPLETE/NEEDS_INPUT marker. Safe implementation remains.


## Phase 7 exact continuation — implemented in part, NOT released

Progress `[██████░░░░] 60%`. HEAD `03d1cce`; all Phase 7 source is uncommitted.
Original dirty source is preserved in private source checkpoints. No production
migration, deployment, settings changes, enabled tests or messages in this phase.

Implemented in source:

- Recovery Collections: bounded native receipt facts, historical officer evidence,
  payment modes, confirmed purpose partitions/residuals and filtered/page totals.
- Recovery Portfolio: one scoped native ERPNext aging run with existing voucher
  checks, configured account and posting cutoff; separate gross/credit/net/positive
  aging, current follow-up workload and promise pipeline. Scoped PLE preflight cap.
- Recovery Operations: promises, integrity-checked recurring performance, current
  validated advance capacity, allocation/reversal history, current effective credit
  positions and credit approval/hold/
  temporary decision history, persistent risk, private-note-free reviews, message
  acknowledgment and escalation SLA. Applications/history are not extra cash.
- Recovery Forecast Analytics: target overlap/calendar proration and historical
  attribution; immutable snapshot trends/gross/capped/completed errors/discrepancies.
  Original snapshot scope remains full-company; observations are not summed cash.
- Four workspace report shortcuts and native export gates. No new analytics job,
  shared result cache, communication transport or feature activation.
- Read-only execution-local account-scope memoization eliminates repeated scope
  scans while retaining native source/document checks. Context resets at return/
  error; ordinary mutation services remain uncached. Recurring reports preload a
  native bounded child set; original mutation callers keep locking reads.

Verified:

- 103 site-free Python / 26 Node tests PASS, JS syntax and diff checks PASS.
- 16 guarded isolated analytics DB cases PASS, including complete native credit
  source/field checks, real order/delivery/invoice exposure, hold/release and expiry. Real submitted/cancelled
  receipts, native aging 1,000 receivable/75 credit/net 925, workload/pipeline/cutoff,
  recurring integrity/generation, confirmed advance/revocation, credit/hold history,
  target proration, completed immutable snapshot, allocation reversal and six full
  accounting hashes. No accounting writes by reporting services.
- 250 promises: 633 SQL statements/about 0.31s; page 3 has 50 rows with full 500
  filtered total. Budget <1,000 statements/<5s. Initial 28,101-query/10.8s defect
  fixed by execution-local scope reuse. Assignment and user revocation tested
  between executions; this does not certify every dataset at maximum volume.
- Five loopback HTTP cases PASS: all four native report/source-role gates,
  partial customer/cross-company denial, export/Guest denial and user revocation.
  Current credit positions additionally pass financial-source role denial; earlier
  run also passed seven forecasting HTTP regressions. Repeated synthetic
  target date collision fixed with unused-period search; no application bypass.
- Chromium PASS all four routes/new operational selectors, populated promises and
  portfolio/aging/pipeline, grouping/mobile; no page errors/unexpected HTTP failures.
  Server-date defaults fixed an actual timezone boundary issue. Latest private web
  reload and workspace-to-report navigation pass, including current credit positions.
- Four supported migrations PASS across two private namespaces. Complete raw
  settings and six financial hashes unchanged; four reports imported. Previously
  fresh namespace remains empty, without policy, all seven forecasting flags OFF.
- New separate Phase 7 Frappe/ERPNext/app fresh install PASS: four native reports,
  ten communication models/indexes/Cron, narrow Contact role, persisted retention,
  no policy/accounts and all seven forecasting flags OFF. No production copy.

Docs updated: analytics definitions, API, architecture, security, automation, user,
installation, QA and troubleshooting, plus README/CHANGELOG. Final consistency and
confidentiality review remains mandatory.

Latest continuation: current `credit_positions` implemented with complete native
GL/order/delivery/billing/approval visibility and source-field checks; existing
ERPNext exposure and active-temporary/hold semantics retained. Today only, 100-account
cap, no private reasons, no writes or sales enforcement. Source memo cleanup verified
on nested execution/error. Real standard order 100 + linked delivery remains 100;
independent delivery adds 100, then invoicing replaces delivery exposure with GL
receivable without double counting. Hidden sources/fields fail closed. Six accounting
contents remain unchanged around all report reads. Prior legacy docs corrected.

Production read-only baseline saved privately; forecasts remain OFF, no policy.
Supported current database/files/config backup is fully verified, and four final
isolated migrations passed with complete raw settings/accounting unchanged. No Phase 7
production migration/deployment yet. Fresh remote fetch equals local HEAD `03d1cce`.

Browser exposed a real Journal Entry access defect in the new current-credit adapter:
Frappe omits Table fields from scalar lists. The adapter now checks actual table
permlevel and child fields explicitly, with a real journal regression. Final DB16,
HTTP5 and workspace/populated/mobile browser retests PASS after private web reload.

NEXT: confidentiality-reviewed cohesive source commit/sync; selected production migration/build/cache/graceful reload, then read-only
settings/accounting/permissions/assets/process verification. Document release and
sync before Phase 8. Progress remains 60%; no external input blocker and no markers.
