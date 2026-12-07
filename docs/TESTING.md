# Testing and verification

Private early native submit-permission candidate PASS: prepend only
self.check_permission("submit") before post_write_off_settlements; the remaining
native helper body AST is exact. Eight refused calls preserve all 1120 groups
and callback counts, including the other-company operator. Own-company native Loan
Manager/Accounts User still posts/cancels the independent 11052.36 write-off;
36 chart/12 GL checks, outer rollback/general queues/source hashes exact,1446
callbacks discarded, process 0. Native method restored; no source adoption.
This proposal does not clear the original native failure, actual RQ lifecycle,
HTTP/all-role scope, accounting rounding/moratorium failures or production release.

Caller-owned native savepoint containment PASS for eight refused settlement
helper calls: EACH restores all 1120 database/configuration groups and full Loan
state. The other-company post helper still inserts one draft before PermissionError;
its after-commit callback count increases by one and remains after savepoint
rollback. Callbacks are never executed; outer full rollback discards them. 36 chart/
12 GL checks and final full rollback/queues/source restoration PASS, process 0.
This is database-only caller recovery; native helper atomicity remains OPEN.

Static exact-source review reads 6925 Python files and finds four literal helper
references: normal-mode deferred enqueue and test-mode direct invocation for both
helpers. Native enqueue captures user; async worker restores it. Ordinary uncaught
worker exception rolls back before error logging/monitoring and error-log commit,
then re-raises; success commits. Finally hooks/callbacks remain a separate scope.
Five reviewed native source hashes are exact. No worker execution or HTTP clearance.
Initial AST review selected a class execute_job with the same name and failed
before any DB connection; retained. Corrected module-level selector passes.

Native direct settlement helper authorization PASS for an own-company Loan
Manager/Accounts User without System Manager. Reporter, recovery auditor and Guest
receive PermissionError on both helpers, with exact counts/full Loan state; all
1120 groups/queues/native sources restore. Other-company operator creation gate
FAILS: post-write-off helper raises PermissionError after inserting one draft
11052.36 Loan Write Off (docstatus 0). No GL or Loan change; entire rollback/queues
exact. Failure and diagnostic remain immutable. Methods have no whitelist decorator;
native run_doc_method checks whitelisting. No HTTP exploit/exposure or posted
accounting is claimed. Caught-error per-call atomicity remains an OPEN gate.

Separate native cancellation company gate PASS: an other-company Loan Manager/
Accounts User receives PermissionError before counts or Loan state change, while
the own-company operator cancels the valid write-off. Seven refused helper calls
and two authorized calls,36 chart/12 GL checks, all 1120 groups/queues/native
sources exact. This separate gate does not invoke or clear the failed
other-company post-write-off creation path. No RQ/HTTP/every-role clearance.

New native split-accrual rounding gate OPEN: a December 7 first installment demands
118.36, while native November 7–30 and December 1–6 monthly accruals are 94.68 and
23.67, total 118.35. An independent Decimal oracle confirms each segment and the
whole 30-day schedule; difference 0.01. Failure restores all 1120 groups/general
queues and occurs before settlement helper execution. Uses the PRIVATE selector;
no financial rounding correction or original native clearance is adopted.


Native Partial Settlement isolated PASS: supported Interest/Principal offset on a
NEW rollback-only product allocates 100 to interest, then 966 to 18.36 interest and
947.64 principal. Exact demand balances and both cancellation steps pass, with
36 chart/12 GL checks and all 1120 database/configuration groups/general queues/
native sources restored. No waiver or write-off documents. Uses the PRIVATE
unadopted selector; does not clear original native accrual failures or full async
settlement. Both earlier native fixture validation failures remain retained with
exact rollback. No production or installed-source changes.

Separate native direct-helper gate PASS on explicit synthetic December 6 dates:
post_write_off_settlements creates exactly one 11052.36 remaining-principal write-off
(12000 minus 947.64 paid principal), with balanced expense/principal GL. Native
cancel_linked_repayments_and_write_off cancels it and reverses GL; written-off
amount returns to zero. 36 chart/12 GL checks, all 1120 groups/general queues/native
sources/original selector exact; in_test/in_import false. Helpers are called
DIRECTLY in the owned rollback transaction. Registered callbacks are discarded;
no RQ worker or callback executes. This does not clear the December 7 rounding
failure, async settlement, all roles or production release.

Full Settlement callback boundary also PASS: 36 chart/10 GL checks, native
Settled/Disbursed transitions, expected submit/cancel callbacks REGISTERED ONLY,
no write-off/waiver execution,1120 groups/queues/native sources restored exactly.
The initial stale disbursement cleanup failure remains retained; native reload
before cancellation fixes the harness. Static AST review hashes six repayment
methods and confirms deferred execution remains a separate accounting gate.

Latest isolated Phase 10 evidence: EMI moratorium capitalization's full 14-row
contractual schedule matches an independent Decimal oracle, including 362.96
capitalized interest and 12362.96 scheduled principal. The Add-to-first treatment's
14-row oracle also matches. Native first-payment reconciliation remains FAILED:
Add-to-first demands 481.32 interest but accrues 118.36 (gap 362.96); capitalization
demands 121.94 but accrues 118.36 (gap 3.58). Both failure transactions restore every
1120 database/configuration group and general queue IDs. These use the PRIVATE
unadopted selector; no original-selector clearance or financial patch is claimed.
The separate capitalization schedule-only gate passes 28 chart/two GL checks and
native cancellation,1120 groups exact,1348 callbacks discarded.

Line-of-Credit native two-tranche lifecycle PASS: both 6000 principal schedules stay
Active; private selector includes both or the requested disbursement only; native
12000 limit utilization and cancellation restoration match. Schedule-only 32 chart/
four GL checks and separate accounting 36 chart/eight GL checks pass. Actual interest
is independently rounded per tranche: 1.97 + 1.97 = 3.94; whole-loan rounding 3.95 is not
substituted. Repeats and specific-tranche calls create no duplicates; synchronous
native GL cancellations net each voucher to zero. Each restores 1120 groups/general
queues/native functions and full source hashes,1369/1402 callbacks discarded.
Native in_test/in_import remain false. Commits, email and RQ execution are denied;
only native after-commit registrations are allowed and then discarded. Existing
settings remain unchanged. No full repayment/settlement, executed deferred jobs,
proposal adoption, full installed-app security or production release clearance.
Native Loan Manager/Accounts User operator scope also PASS: one NEW native user
with own-company User Permission, no System Manager, creates/repeats both 1.97
accruals; two other-company process attempts raise native PermissionError with
unchanged process/accrual/GL counts. Same 36 chart/eight GL checks/1120 groups exact,
1409 callbacks discarded and process 0. User/grants are rolled back; no
permission mocks or HTTP/every-role/full installed-app security clearance.

Private native QA may select its existing isolated site with `PR_QA_SITE`;
precision QA also accepts `PR_QA_PRECISION_SITE` to retain a separate namespace.
Both require a simple `.invalid` name and the existing private MariaDB/socket
guards. `PR_QA_SITES_PATH` may select the bench's own `sites` directory under the
private QA root; run from that exact directory. This keeps its installed-app
module discovery separate from other benches' `apps.txt` files.
For independent benches, `PR_QA_REDIS_DATABASES` accepts an explicit JSON
object such as `{"redis_cache":12,"redis_queue":13,"redis_socketio":14}`.
All three roles are mandatory when specified; values must be integers 0–15 and
the configured URLs must match the exact private Unix socket plus selected DB.
Without it the original DB0 URL contract remains. Provision and verify namespaces
before testing; these options do not create sites, flush Redis or permit TCP.
Separate cache DBs prevent benches from sharing Frappe's global asset manifest.

Observed development checks on the v16 deployment (not a portable automated test suite or unique test count):

| Area | Observed result |
|---|---|
| Aging freshness | 46 explicit checks passed |
| Scheduled aging activation | 44/44 eligible customers verified |
| Ledger calculation and independent SQL comparison | 24 explicit checks; 44/44 commercial customers reconciled |
| Native ledger identity comparison | 226/226 rows matched in commercial scope |
| Historical ledger correction | 29 checks; 220/220 statements (208 direct, 12 date-adjusted) |
| Ledger API | 72 checks passed |
| Browser | Ledger rendered; actual PDF and XLSX exports received |
| Release source audit | Compilation, JS syntax, whitespace and targeted sensitive-pattern scan passed for changed files |

Counts are historical and may overlap. Native historical comparison initially found a future-opening difference; verified adjustment corrected the diagnostic without changing accounting data. PDF download initially failed in browser handling; Fetch/Blob correction produced a downloadable PDF. Full export regression console output was not supplied.

## Reproduce on staging
Use synthetic customer and payment data. Test opening entries before/inside/after range, returns, partial credits, empty/negative balances, cancellation, default finance book, pagination, changed fingerprints and invalid inputs. Compare native and custom totals and source identities. Test assigned-only, unauthorized, field-restricted and cross-company users via actual HTTP, not only mocked permissions. Verify no unexpected accounting writes. Verify scheduler flags, locks, reruns, duplicate prevention, resolution and rollback. Test PDF page breaks and spreadsheet numeric values and formula-injection protection.

Fresh installation, migration, actual payment-to-risk resolution, large ledgers and complex Journal/foreign-currency cases remain release-hardening work. Avoid running destructive tests on production. See [limitations](LIMITATIONS.md).

<!-- PHASE4_V2_DOCUMENTATION -->
## Phase 4 V2 verification record

The following scenarios were verified in the reference environment:

| Scenario | Verification |
| --- | --- |
| Commitment capacity | Service integration |
| Fixed and running schedules | Schedule and generation checks |
| Explicit payment instructions | Financial service integration |
| Fixed invoice advances | Actual submitted reference integration |
| Zero outstanding settlement | Native invoice payment and generation |
| Payment cancellation | Native ERPNext cancellation |
| Amended payment | Native amendment and independent allocation |
| Duplicate reversal | Repeated reconciliation |
| Scheduler reconciliation | Enabled direct service transaction |
| Background workers | Actual RQ execution with features disabled |
| Financial indexes | Definition and idempotency checks |
| Monitoring interface | Authenticated administrator browser inspection |
| Sharing controls | Scoped permission checks and sharing audit |
| Legacy compatibility | Selected balance and commitment smoke tests |

The native cancellation/amendment integration passed 42 checks.
The repository source validation covered 103 Python, 23 JSON and
5 JavaScript files with no syntax errors at that checkpoint.

Financial integration transactions were rolled back.
Record counts and feature settings were checked after rollback.

Agreement approval fixtures were simulated in selected accounting
integration scenarios. Separate lifecycle approval service checks
were performed during development.

### Safe repeatable verification

On staging, reproduce commitment creation, schedule approval,
installment generation, instruction confirmation, allocation,
native payment cancellation and amendment, and financial review.

Compare customer ledger balances, invoice outstanding, commitment
received amounts, remaining amounts and active allocation totals.

Verify duplicate generation and reconciliation prevention.

Run Python parsing, JSON validation, JavaScript syntax checks and
git diff --check before release.

Do not run native accounting mutation tests on a production site
without explicit authorization and appropriate safety controls.

### Outstanding automated testing

At the Phase 4 source inventory no conventional test suite was present.
Phase 5 adds the maintained suites below; coverage does not certify
every prior workflow.

Current isolated installation, forecast concurrency, forecasting RQ,
restricted HTTP and browser evidence is recorded below. Independent
concurrent allocation/recurrence writes and all enabled operational forms
remain outside that coverage.

The completed smoke test is not a full Phase 1–3 regression suite.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## 2026-12-04 — UI consolidation verification

Reported deployment checks:

- Site database backup completed.
- Site migration completed.
- Application asset build completed.
- Web and SocketIO restart completed.
- JavaScript syntax checks produced no reported errors.
- Python compilation completed.
- Git diff whitespace validation completed.

Operator-reported browser checks: 10 of 10 passed.

1. Customer autocomplete and direct profile opening.
2. Overview and financial balances.
3. Accounts and General Ledger.
4. Recovery and follow-up dialog.
5. Advanced commitments and agreements interface.
6. Credit profile and credit request dialogs.
7. Risk and aging reports.
8. History section.
9. Customer switching and data refresh.
10. Search controls and checkbox rendering.

Sidebar grouping and compact labels were additionally verified
through browser screenshots.

These checks are operator-reported UI verification, not an
automated test suite or complete financial transaction regression.

## Phase 5 durable regression commands

From the app repository, using the bench Python environment:

```bash
../../env/bin/python -m unittest discover -s payment_recovery/tests -q
node --test payment_recovery/tests/forecast_center.test.cjs
```

The current site-free suite has 63 Python tests and 26 Node tests passing on 2026-12-04. Python tests cover settings/default persistence contracts, assignment service guards, retention savepoint/audit failure paths, scheduler lock/commit/failure behavior, full-company snapshot authorization, legacy shares, nested scope tampering and completed/partial/zero/legacy accuracy metrics. Node tests exercise stale asynchronous success/error handling across cached page hide/show, accessibility labels, disabled targets and snapshot save states with a minimal synthetic DOM/framework harness.

These suites do not connect to production, run external sends, or prove real concurrency, native HTTP/database security, populated browser behavior or migration correctness. The previous ad hoc production assertions are historical evidence only and were not rerun. See [verification ledger](DEVELOPMENT_STATUS.md) for isolated integration progress and remaining gates.

### Isolated continuation checks

From the guarded private QA sites directory, use the bench Python with
`-m payment_recovery.tests.integration_forecasting` (nine cases),
`PR_QA_SITE=recovery-qa.invalid ... -m payment_recovery.tests.concurrency_forecasting`
(eight independent-session races), and `-m payment_recovery.tests.queue_forecasting`
(real dedicated RQ queue; synthetic jobs only). These are opt-in integration
programs, excluded from site-free discovery. The concurrency runner owns and
restarts whole transactions on confirmed database conflicts; it never retries
validation/permission denials. Services do not commit or roll back a caller's
unrelated transaction. Scheduler entry points own their transaction retries.

The known-receipt test submits and cancels synthetic ERPNext Payment Entries
through standard controllers, checks inclusive dates and saved gross/capped
accuracy, and compares every stored field of Payment Entry, GL Entry and Payment
Ledger Entry before/after evaluation. No production data or credentials are used.

`-m payment_recovery.tests.http_forecasting` exercises seven authenticated loopback HTTP cases with ephemeral in-memory API tokens. `-m payment_recovery.tests.browser_fixture` provisions the populated fictional browser customer through standard journal and authorized commitment controllers. Both refuse normal bench sites. Browser fixtures are retained for repeatable UI checks; integration test cases roll back their case transactions.

The prior-phase compatibility case uses standard synthetic Journal Entry and
Payment Entry controllers, authorized promise creation, partial purpose-aware
allocation, duplicate rejection, cancellation and repeatable reconciliation.
It checks forecast remaining promises/actual receipts and full accounting
checksums around recovery operations. It does not certify every recurring,
credit approval or lifecycle workflow.

## Phase 6 release verification

The site-free suite contains 77 Python cases, including 14 communication policy
cases. Phase 5's 26 Node cases remain separate. All commands below run from the
guarded private QA sites directory with the bench environment Python:

- `-m payment_recovery.tests.integration_communication`: eleven isolated rollback cases
  for independent template approval/invalidation, encrypted consent, draft/audit
  dedup, blocked native mutations/shares, honest manual initiation, quiet/cooldown,
  stale primary Contact/opt-out/template rejection and escalation lifecycle/source facts, approved/generated recurring installments
  and real risk-register age/severity/resolution. Each case has its own fictional customer/account.
- `-m payment_recovery.tests.integration_communication_outbox`: twelve real committed
  cases for claims/acceptance, rejection/backoff/exhaustion, uncertainty/abandonment,
  opt-out/disabled customer, event dedup/internal task, 20+1 batching, signed callback replay/state, late/early
  finalization, reminder reuse, latest-editor approval denial and cancellation.
  Six full accounting table contents are hashed before/after. Messages/audits and
  generic internal tasks remain fictional; policy settings are restored.
- `PR_QA_SITE=recovery-qa.invalid ... -m payment_recovery.tests.concurrency_communication`:
  five independent-session races (draft identity, exactly one provider invocation,
  callback nonce replay source event identity and current policy disable against an older dispatch snapshot). Raw Redis counter is used for
  the provider probe; application cache serialization is deliberately avoided.
- `-m payment_recovery.tests.http_communication`: seven restricted authenticated/guest
  loopback cases, including partial/native scope, assignment/roles, immutable
  CRUD/export/share, dedicated native Contact scope and consent, legacy shares
  POST-only/disabled delivery and signed raw JSON callback/replay over HTTP (including legacy Accounts Manager compatibility). Synthetic receivable journals use standard
  cancellation at teardown to preserve other suites' initial balances.
- `-m payment_recovery.tests.queue_communication`: dedicated plain RQ Worker,
  forked Frappe execute_job, real scheduler/outbox commits and repeated-cycle
  message attempt/audit counts, real source selection, internal task, independent escalation and reminder dedup. It never consumes general notification queues.

`browser_communication.cjs` uses the same private Playwright/library environment
as the forecasting browser suite. Its loopback guard blocks external URLs. It
checks the populated center, consent controls, approved preview, persisted draft,
filters/mobile, native account/promise context, manual escalation/review, disabled policy and read-only auditor forms; no external composer is opened. `browser_communication_fixture`
creates only retained fictional data and native receivable journal fixtures.

See DEVELOPMENT_STATUS.md for current outcomes; a command's existence is not
proof it passed. No live provider, real delivery or enabled production test is
included. The QA web has no Socket.IO process, so only that known endpoint's 404
is excluded from browser network checks. Reload the private web after source/
hook changes; clear-cache alone does not reload imported Python modules.

Phase 6 release outcomes: 77 Python/26 Node; eleven rollback workflow cases,
twelve committed outbox cases, five real races, seven HTTP cases, real RQ source/
internal-task/escalation/reminder processing and populated desktop/mobile/auditor
browser PASS. A second private Frappe/ERPNext/app install and four Phase 6 upgrade
migrations pass. Production verification uses full six-table accounting hashes,
owner settings, exact user-role assignments derived from a verified backup, prior
Contact permissions, disabled flags/API/jobs, source-matching assets and fresh
process PIDs. Has Role also stores Page/workspace metadata: its expected new Page
rows must be distinguished from User assignments. Normal legacy last_sync/modified
updates are operational timestamps, not configuration changes. No production
enabled/deletion/concurrency test or real external message was run.

## Phase 7 analytics verification

Fast checks remain unittest discovery plus the Forecast Center Node suite. Additional
opt-in guarded modules are `integration_analytics` (native ERP receipts/cancellation,
aging, recurrence, advances, credit approvals, targets/snapshots, scopes, accounting
content hashes and 250-promise query budget) and `http_analytics` (loopback native
report/API/source-role/export/Guest/revocation checks). `browser_analytics.cjs` uses
private Chromium and a synthetic loopback site for all four routes, operational
dataset changes, populated promise/portfolio, grouping and mobile. No enabled suite
may target production. Database tests use the same private socket guards described
in the existing forecasting test guide; API credentials are never logged.

The 250-row query gate requires <1,000 SQL statements and <5 seconds, full filtered
totals and bounded displayed pages. It is not a maximum-volume certification for
all reports. Fresh installation and repeated migration results are separate from
unit/browser success. Exact latest counts and remaining gates are recorded in
[Development status](DEVELOPMENT_STATUS.md); Phase 7 selected deployment gates pass.

Current-credit integration also exercises standard submitted order/delivery/invoice
exposure and linked billing, hold/release, temporary expiry, native hidden-source/
field denial and unchanged complete accounting hashes around reads. The scope memo
has nested/error cleanup coverage. Latest maintained results: 103 Python, 26 Node,
16 analytics database and five analytics HTTP cases; consult the status checkpoint
for release/deployment boundaries.

## Phase 8 configuration foundation — private verification

Current results: 113 site-free unit tests, 26 Node regressions, nine native configuration database cases,
two independent-session configuration races, three authenticated loopback HTTP cases
and Chromium native configuration desktop/mobile checks PASS. Nine existing forecasting and sixteen existing
analytics DB regressions also PASS (250 promises: 633 queries/about 0.3 seconds).
Four supported isolated migrations preserve complete raw Single settings and six
accounting full-content hashes. Configuration DB/race checks hash the same contents
before/after operations; rollback is not their sole evidence. No production tests
or real messages. Run database suites sequentially: overlapping chart creation and
fixture metadata mutation can legitimately conflict under MariaDB snapshot isolation.

Commands use the bench env Python. Site-free: `python -m unittest discover -s
payment_recovery/tests -q`. From guarded private QA `sites` directory:
`python -m payment_recovery.tests.integration_company_configuration`, then
`PR_QA_SITE=recovery-qa.invalid python -m
payment_recovery.tests.concurrency_company_configuration`, then
`python -m payment_recovery.tests.http_company_configuration`. Follow the private
infrastructure checkpoint for interpreter/credential paths; never use production.
The browser script is `payment_recovery/tests/browser_company_configuration.cjs`
with the existing private Playwright/password environment. It reads the fixture
created by the HTTP suite and exercises an unsaved native form; no form is saved.

Coverage: default Single authority/duplicate rejection, explicit/context resolution,
PKR/USD separation, current account metadata, flags/thresholds/intervals, enabled users,
restricted native create/save/list/direct read, revocation, old/new sharing denial,
immutable identity/db_set/deletion guards and native UI account/currency switching.
Independent races verify exactly one native registration and stale default editor
rollback/retry followed by the intended validation denial. No default rebind commits.
Additional guarded suites: `python -m payment_recovery.tests.integration_company_scope`
and `python -m payment_recovery.tests.http_company_scope`. The former checks twelve
same-customer/two-company native/forecast/analytics/sync cases and compares full raw
Single/six financial contents before rollback and afterward. It includes a normally
submitted USD journal, authorized promise and Customer360/credit/dashboard checks.
The latter verifies
actual Frappe HTTP argument filtering, unauthorized-default denial, native lists and
separate USD results plus operational dashboard/Customer360/credit/ledger/aging/
communication routing, restoring temporary synthetic activation afterward. Run ALL
shared-DB suites sequentially. Site-free tests now116/Node26 pass; analytics16 remains
below its query/time budget (926SQL/about0.400s for250promises).
Company job DB/race/RQ, Forecast Center company browser and consolidated native/HTTP
checks now have initial evidence below. Comprehensive reference/Desk coverage and
these historical slice counts are superseded by the final Phase8 release evidence
in DEVELOPMENT_STATUS; final isolated/deployment gates now pass.

### Company jobs and Forecast Center — current private slice

124 site-free Python and30 Forecast Center Node tests pass, including company
transaction isolation/durable identity and stale company responses/confirmation/
conflict backoff. Initial company DB5, independent races3 and dedicated forked RQ
pass. Four supported migrations preserve raw owner/company settings and six complete
financial tables and replace seven schedules without old duplicates. Fresh installation
passes the final corrected no-company DISABLED check. Chromium passes desktop/mobile
Forecast Center company selection, explicit requests, delayed PKR-versus-USD response
isolation and own settings form. New consolidated DB4 and company HTTP6 pass for
separate currency/native/source scope, disabled metadata and export denial. Final
reruns after fixture/conflict refinements and remaining Desk/reference gates are
tracked in DEVELOPMENT_STATUS; these results do not constitute Phase8 release.

Run these shared-DB modules sequentially from the private synthetic sites directory:
`payment_recovery.tests.integration_company_jobs`,
`payment_recovery.tests.concurrency_company_jobs` (requires PR_QA_SITE),
`payment_recovery.tests.queue_company_jobs`,
`payment_recovery.tests.integration_company_migrations`,
`payment_recovery.tests.integration_company_consolidated`.
The updated `http_company_scope` includes consolidated native/API/export checks.
`browser_company_forecast.cjs` uses the private Playwright runtime and a temporary
synthetic scheduler-company fixture; preserve/restore activation around it. Never
use production or general notification queues for these tests.

Final current slice:124 Python/30Node,79 sequential DB cases, company races3 plus
original forecast races8, dedicated real company RQ, company HTTP7 and both actual
administrator/additional-only Chromium flows PASS. Final four supported migrations
preserve owner/company settings/six financial contents, five native reports, new
configuration Page and exact Workspace source bytes. The guarded
`python -m payment_recovery.tests.browser_company_driver` restores activation and
uses an ephemeral real named-user session, disabling that QA user afterward.
Use `tests.metadata.import_metadata` for private metadata setup: direct Workspace
imports in developer mode can trigger native source export/delete hooks. Its native
fixture context prevents that and checks source bytes; supported migration is safe.
A delayed-response browser probe must not await Frappe's AJAX-idle route promise
while holding the response being awaited. No wider Phase8 release is implied.

Phase8 native identity verification (released):
`python -m payment_recovery.tests.integration_account_identity` runs four guarded
private-site cases: arbitrary-key duplicate rejection, immutable company/customer/key
through save/ignore_validate/db_set, same customer across companies and history/key
preservation, and a raw-insert constraint bypass attempt.
`PR_QA_SITE=<isolated.invalid> python -m payment_recovery.tests.concurrency_account_identity`
runs two true independent writer races with different keys; native and raw insertion
each leave exactly one company/customer pair. Both suites PASS. Repeated constraint
DDL and four supported migrations preserve exact account/history/settings and six
financial table contents. Python127 PASS. Node33 PASS includes detached panel data,
late cleanup and retained-dialog mutation denial. Combined company/Customer360 and all-center browser
verification PASS for Administrator and an additional-only named real session; no production enabled tests or migration were run.

A genuinely fresh final-source isolated namespace also PASS: composite unique
account identity, five reports, configuration Page, no registered company/default,
authorized initial Single write/setup metadata, seven company jobs DISABLED, default
retention365 and all seven forecast flags OFF; no accounts/policies/financial rows.
The final ordered full server gate driver PASS all23 modules: DB84 cases, races15,
three actual dedicated RQ modules, authenticated HTTP29, combined Administrator/
named-browser driver and four supported migrations. Supplemental native Data Import
controller gate PASS all28 standalone models for Administrator and a named manager
(56 combinations), before file/row processing. Deployment remains a separate gate.

## Phase 9 verification record

Site-free `test_enforcement_policy` covers Decimal/native-basis decisions and
boundaries. Guarded `integration_enforcement` imports only its three explicit
schemas, runs native sales lifecycle with whole-case rollback, and checks complete
existing financial/settings contents. `concurrency_enforcement` needs
`PR_QA_SITE=<private .invalid site>` from the private socket sites directory; it
retains fictional drafts/submitted orders/audit and restores temporary modes.
`http_enforcement` uses the private loopback server and ephemeral tokens, restores
modes, and checks existing accounting/settings hashes; run suites sequentially.
Missing-limit rejection audit correction passes HTTP. Current evidence: native18,
HTTP7, four independent-session cases, actual dedicated RQ, expanded request/reviewer/Workspace/history/mobile browser and
four migrations (before newest report/workspace), Python135/Node33. Native history
251/page50 completes in0.044s;2,001-row overflow fails closed. Native cases include
partial billing/cancellation/amendment, update-items, workflow and CSV parsing plus
actual native row insert/submit with caller-owned rollback. They do not certify the
import batch loop/provider or custom workflow tasks. Complete parent/child sales
contents and owner settings are hashed. Races include current-draft hashes after
transaction-owner1020 retry, monitor consistency and exactly one consumed exception
for the same draft. Monitor permissions/facts share one read-only snapshot; actual
sales decisions retain current locks. Full final-source fresh/upgrade/browser/RQ,
broader prior-phase/security/performance and release gates remain open. Private logs and
credentials never belong in the repository. See SALES_ENFORCEMENT and current status.

Final Phase9 gate rerun: the original ordered driver passed26 modules, then stopped
on browser assertions. The currency assertion now waits for Bootstrap dialog
readiness; a real retained-dialog navigation gap was fixed with route dismissal
and listener cleanup. Resumed browser and native import gates PASS. The final six
migrations are running sequentially. Expanded migration checks hash ten financial/
sales parent/child tables, complete owner/company settings, account identities and
assignment/sales evidence; currency metadata, reports, Workspace source bytes,
OFF defaults and indexes are asserted. Deployment remains a separate gate.

Final sequential Phase9 verification PASS all29 modules after the documented
resumed browser tail:102 native DB cases,19 independent races,36 HTTP cases,
four dedicated forked RQ modules, company/sales browser drivers,31model×2actor
native import denials and six supported migrations. All three namespaces migrated
twice; ten complete accounting/sales parent-child contents and owner/settings/
identity/history/evidence hashes match. Python135/Node33 and all JSON/JS/Python
syntax/diff/confidentiality checks PASS. Logs preserve the original failures; only
the final results establish success. Selected production deployment is still pending.

Phase9 selected deployment also PASS: current supported verified backup, migration/
build/cache/graceful workers, seven healthy services/fresh PIDs and five nginx assets.
Private preservation evidence attributes exact live native draft saves, two normal
GL temporary-name finalizations and normal scheduler timestamps. No submitted
financial values, owner flags/roles or recovery identities/history were changed by
QA. No production policies/enabled tests or external messages. See current status.

## Phase 10 focused verification — final release pending

Latest continuation:157 Python and39 Node tests PASS. The composed ordered39-module
reference gate passes:30 unchanged backend modules from the final run, the focused
company browser correction, and the remaining8 browser/enforcement/import/migration
modules. Original failures remain private. Customer 360's browser regression models
a local calendar one day ahead of the server and checks actual ledger HTTP200 and
ledger/aging server-date inputs without dismissing unexpected dialogs.

A controlled300ms native mobile-chunk delay reproduced two detached-SVG errors.
Source-map resolution identifies Frappe Charts `BaseChart.makeChartArea()` called
by retained resize listeners. Forecast Center now owns its chart and calls native
`destroy()` before content replacement/company change/hide. Four Node lifecycle
cases verify disposal order. A later broader-dependency browser run also reproduced
a LIVE chart's SVG swap during native SMIL entry animation; lifecycle disposal alone
does not protect that case. The chart now uses supported `animate: false` and
`disableEntryAnimation: true` options. The real browser resizes both ways three
times during initial data rendering and retains strict error assertions. All three
broader-dependency named browser modules and the reference company browser pass.
The final exact-candidate300ms mobile-delay/initial-resize check also passes.
A private port preflight initially rejected TIME_WAIT before any web/test run;
normal socket reuse fixed that infrastructure check while retaining rejection
of active listeners. Asset manifests for different private benches use separate
private cache namespaces; no production cache or test error filter was changed. No core/Chart monkeypatch or filtered error was
used. The tests retain the actual viewport transitions and native mobile asset.

A separate synthetic old-framework namespace now passes an actual Frappe16.53.0
->16.63.1 migration and one repeat.47 original-column table hashes cover financial
parents/children, all app models and native company/customer/account/scope records;
raw recovery Single settings and User roles also match. Named native statement
1000 minus75 remains925 after each migration. Supported SQL/files/config backup
was fully verified first. The initial byte-identical site-config assertion failed
because native Flow provisioning adds one generated secret: source-reviewed
validation permits that single new key, preserves EVERY old value, and requires
unchanged resulting bytes on repeat. The failure is retained; financial/settings/
history assertions were never weakened. This private result does not authorize a
production framework upgrade.

Use the same guarded private socket-only QA sites directory and bench Python as
above. Run DB suites sequentially. New modules are `integration_customer360`
(5 cases), `concurrency_commitments` (4 independent-process races),
`integration_aging` (4 native invoice/payment/cancellation/risk/health cases),
`http_customer360` (2 authenticated statement/export cases), and
`browser_customer360_driver` (real dedicated named login, populated journal,
filter, actual Excel blob download and mobile). The browser driver uses the same
private Playwright/runtime environment and disables its dedicated user in finally.

Native statement and aging fixtures roll back and compare full financial/raw
Single contents; statement checks include journal/payment children. Financial
races intentionally retain fictional submitted receipts and immutable allocations,
compare all twelve native accounting/sales parent-child contents and raw Singles,
and restore temporary feature flags. Never run these modules on production.

Forecast and analytics exact-total cases now create rollback-owned customer/account
pairs, preserving earlier committed race/RQ fixtures. Their assertions remain exact;
query/time gates are unchanged. Analytics16 PASS with250promises797SQL/0.322s.
Latest site-free suites:147Python/33Node PASS. Native aging independently verifies
invoice200, partial receipt75 ->125, standard cancellation ->200, full settlement
->risk resolution, and unsupported journal coverage preserving an existing risk.

Final Phase10 source/fresh/migration/deployment gates remain open. Private dependency
advisory evidence is separate from passing functional tests. `pip check` passed;
`pip-audit` found advisory records and does not certify local framework distributions.


Final Phase10 ordered37-module gate PASS with preserved initial mobile report-render
failure and a readiness fix that retains visible mobile validation. Late focused
health native/RQ/HTTP/browser gates PASS after structured identity/owner binding and
source-before-schema guards. A separate rollback-owned legacy-company suite passes2
native cases; actual named HTTP PDF and print output is parsed and checked alongside
XLSX. Eight migrations across4private namespaces preserve12financial parent/child
contents plus settings/health/history/evidence. Fast tests147Python/33Node PASS.
These functional results do not close the remaining runtime advisory, production
release/version/deployment and final compatibility review gates.


`integration_legacy_recovery` covers the prior-phase legacy follow-up/matching path
on its own rollback-owned company. `http_aging_health` adds native REST/set-value
scope/mutation denials. `queue_aging_health` uses a dedicated real forked RQ queue
for durable health success ->partial failure ->recovery with all12source financial
contents/raw Singles unchanged. These complement the initial37-module gate.
Actual health company/customer DB indexes pass on all four private namespaces;
the migration gate checks their columns, not only DocField metadata.

`integration_money_precision` adds four rollback-only native cases for explicit
Currency Precision 0/3/6, per-currency formats, custom monetary field precision,
default account currency, active sales facts and OFF-mode behavior. Twelve native
financial parent/child hashes remain unchanged; Single/default/account/currency/
property-setter hashes match after rollback. These cases use the existing private
fresh-install namespace without a web watcher, creating only rollback-owned
company/configuration fixtures and preserving its original empty state. Native
client/default caches are cleared around uncommitted metadata; the resolver is
not mocked. Fast suite now151Python/33Node PASS. The latest ordered39-module gate
includes the earlier37 plus precision and legacy; its final result is pending.
See [dependency review](DEPENDENCY_REVIEW.md) for the separate isolated candidate
scope and four installed-framework requirement conflicts. Functional tests and a
candidate audit do not clear the installed bench's advisory release gate.

Phase10 transition regression: the current fast suite passes151Python/34Node tests.
The sales dialog test models navigation during Bootstrap's opening transition,
then native shown handling and listener disposal, without initiating a POST.
The actual enforcement browser also passes the rapid navigation/zero stale POST,
separate reviewer, history and mobile checks. Eight repeated supported migrations
pass after the correction; the original browser failure is retained privately.
The optimized precision first9-module rerun and supported framework candidate
native gates remain pending; these results do not authorize a framework upgrade.

The subsequent strict analytics rerun initially failed at1053queries/0.430s.
A private query profile identified unrelated-customer permission scans. The
customer-narrowed operational read context now passes17native cases, including
nested native binding denial/restoration and next-execution revocation checks;
250promises require563queries/0.242s against the unchanged <1000/<5s limits.
Current fast suite:152Python/34Node PASS. Full final-source39 rerun remains pending.

Late first-owner wizard regression:157site-free Python tests pass on both reference
and exact private candidate runtimes. The actual candidate native wizard passes
with an Administrator-owned new first user, zero financial records and telemetry
OFF after the narrowly guarded Master Reader omission. Units retain rejection for
normal/existing/profiled/post-setup users and forged document flags. The original
39-module PASS predates this late role fix; final baseline rerun remains required.
Fresh-candidate native fixtures now seed their partial actor themselves and enable
advanced commitments only for the promise scenario/fixture, restoring the previous
flag when that retained fixture is complete. Native candidate analytics17 PASS
550queries/0.274s, communication11 PASS and committed mock outbox12 PASS. These
are intermediate candidate results, not complete framework compatibility.

Supported candidate now records27native/race/RQ modules, native login/private
upload/EXIF/image/PDF parsing plus two preservation migrations, HTTP8 and browser3
PASS. Initial browser DOM errors during rapid viewport changes remain preserved
and require controlled cold/slow-mobile-chunk reproduction; they were absent on
the full-stack rerun. Error assertions were not filtered. Native HTTP statement
fixtures are self-contained and migration empty-state assertions follow the actual
operational fixture SITE. These results do not certify an old-framework upgrade
or clear the dependency findings. Final baseline39 on the late changes is pending.

Full installed-app requirements review rejected an unbound framework substitution
and an actual SQLGlot conflict, without installing either failed option. An explicit
trusted11-root solve succeeds with a separately reviewed released analytics-app
candidate. Its NEW private editable environment installs, passes `pip check` and
157 recovery Python tests; all11 module/source origins are verified. Native
11-app installation/upgrade/hook/financial preservation and wider application
compatibility remain UNVERIFIED. This adds package-level evidence, not production
framework authorization or full-stack release approval.

### Phase10 combined dependency proposal checks (unreleased)

A separate private eleven-app build with both Node proposals produces80 verified
manifest entries. Strict browser checks pass the combined Desk boot/preload URLs,
refreshed Insights SPA and islands, exact chart totals/nested filters, mobile and
unmount. Five recovery browser modules pass against those same assets. A retained
editor block opens, changes locally, cancels and reloads with every persisted
field exact; its original writer is not replayed. Initial stale-preload404s and
QA driver failures remain retained. No errors are waived to obtain PASS.

Live native Python realtime passes two combined Desk clients plus the refreshed
SPA's own socket: actual authentication, polling-to-WebSocket upgrade, ping/pong,
Redis user-room payload, Desk reconnect and invalid namespace rejection. Native
server supported stop exits0. All 45 financial/recovery/raw-Single/config groups
stay exact. Private Unix socket/loopback-only endpoints and browser boot port
adapters do not change production/site configuration or clear Node ws findings.

A retained bounded analytics fixture generates 10,000 SQL rows plus10 lookup rows.
Native derived join/count/sum results pass three executions; page 2 returns IDs 100
through 199, and permission-checked CSV/XLSX outputs parse to the exact 10 groups.
All 45 preservation groups remain exact. No financial rows or script activation
are needed. This is a bounded SQL/Ibis workload, with full DuckDB/ETL, every Desk
placement, exact old-upgrade preservation and operational release gates still open.

An independent old-eleven-app rehearsal now captures all 45 customized native
field sequences before migration, with three matching reads each. Old installation,
setup and 1,183 controller imports pass; complete backups verify before/after
45 additive native field_order Property Setters. All original rows/indexes/settings/
Auth and layouts stay exact at that stage. Actual native upgrade exits0. Strict
layout checks retain their initial User/Web Form failures; source review identifies
six retired standard fields while all retained relative orders match. A narrow
frequency/two-timezone/default repair passes exact other-field comparisons, followed
by independent reviewed 60-table/45-layout preservation PASS both after the first
migration and after its same-version repeat. The case has snapshot reports OFF, keeps all native
patches/validation, never replays the original failed populated fixture and does not
claim every old UI behavior or full analytics/production clearance.

The real file-backed DuckDB pipeline subsequently passes two native private CSV
imports (10000 source rows and10 labels), derived join/count/sum and three exact
executions. Native backend/file identity verifies; permission-checked CSV/XLSX
outputs parse to the exact groups. All 45 preservation groups remain exact, with
telemetry/scripts OFF. A first QA method-name failure is retained. Resume verifies
the existing file hash and imported row count, then adds only the missing input;
it never reimports or overwrites that retained table. This adds native file/engine
workload evidence; preload/worker lifecycle under that workload and other formats/
placements are separate gates.

The retained file-backed query also passes through real native authenticated
RPC with CSRF validation under preloaded Gunicorn: four analytic worker
generations, max-request recycling, HUP and graceful shutdown with exact results.
A separate native FrappeWorker runs three independent horses on that same query,
with its native scheduler lock/paused-site tick. Both owners exit0; all 54 financial,
recovery, identity, Auth, role, setting, Error Log and config groups remain exact.
Private FRAPPE_TUNE_GC=0 is the only runtime mitigation; production stays unchanged.
This expands the earlier synthetic SELECT42 probe to real native file workload,
without claiming every analytics format, placement or deployment configuration.


The next native compatibility gate passes persisted Desk Dashboard, Dashboard Chart
and Number Card links through native routing/rendering, including Show in Desk
reuse, exact number3, shadow roots, widget teardown, mobile, chart/card form previews
and Insights links. Fourteen restricted/Guest direct/list/config/row/claim checks
pass without added grants. Zero unexpected browser JS/HTTP errors;45 financial/
recovery/raw-Single/config hash groups remain exact. The wrong-container timeout
and fixture-path typo are retained QA failures; no document creation is replayed.

Two independent native DuckDB processes pass reader/import overlap: a native CSV
import to an unused synthetic table waits through two observed seconds of reader
ownership, completes after release and adds exactly10rows. Both exits0; existing
10000rows/10labels and original CSV hashes stay exact. Native JSON/JSONL imports
also each return exact10rows. Twenty-nine checks cover private-file ownership,
restricted/Guest previews/import refusal and unsupported TXT rejection. Native
content deduplication caused the initial TXT fixture to retain its JSON filename;
the original failure stays, with a distinct retained TXT payload added on resume.
No old table is reimported, old File metadata changed or assertion weakened.
All45 preservation groups remain exact. Wider ETL remains a separate scope.


The XLSX preflight finds no installed Excel extension. Native read-only source
connections correctly deny extension-inventory filesystem access; an independent
native in-memory inventory reports Excel absent and JSON statically linked.
The initial version/platform-specific artifact request returns HTTP403. A later
request to the exact same official URL using DuckDB's user agent succeeds200;
both observations remain private. The acquired1.4.5/linux_amd64 binary passes
native LOAD with unsigned extensions and metadata mismatch disabled. Installation
uses only the private site's own cache. Native XLSX preview/import returns exact
10rows, and eight restricted auditor/Guest ownership, preflight, preview and import
refusals pass. No denied target table or permission grant is created. All45
preservation groups, prior input hashes and original10000row/10label counts stay
exact. The initial fixture's incorrect unsuffixed-filename expectation is retained;
resume verifies the installed binary and creates one private File/table. Never
replay its creator or replace the retained table. Shared packages/cache are unchanged.
DuckDB documents the format's extension dependency in its
[versioned Excel guide](https://www.duckdb.org/docs/1.4/core_extensions/excel).

Rollback-only native System Settings saves also pass snapshot registration for
Daily, Weekly, Daily again and OFF. Exact native cron, next-execution dates and
one-second due boundaries verify without enqueueing/executing synchronization.
The private scheduler stays PAUSED. Full rollback preserves49 groups, including
financial/recovery rows, all raw Singles/defaults, scheduler events/jobs, Error
Logs and config. No database commit. This is registration/cadence evidence;
enabled first-upgrade preservation and committed scheduler/RQ sync remain open.

Native Workspace assembly subsequently passes in independent Administrator and
restricted-auditor processes:37and34visible pages respectively, including native
Link target existence. All57 captured financial/recovery/settings/config/Workspace/
Dashboard/Error Log groups stay exact. This covers configuration/navigation
assembly, not arbitrary installed-app workflows or chart execution.

A separate retained native workbook/two-query chain combines existing XLSX/JSON
tables through union, filter, mutation, saved-query reference and grouping. Exact
five groups pass three executions (0.1897s/0.0663s/0.0623s); ten transformed detail
rows, pagination and parsed native CSV/XLSX exports verify. Eight native execution/
export API denials cover both queries for auditor/Guest. No source reimports,
permission grants, scripts, telemetry or old query edits. All45preservation groups
stay exact. Never replay the creator or overwrite the retained inputs/queries.

A rollback-only native ToDo snapshot copy also passes native schema creation,
Arrow streaming, latest-complete lookup/readback and no-pending-work repeat. All15
rows×20columns match the native source exactly; output hash remains unchanged on
repeat. Four restricted/Guest start/pending refusals pass. Full rollback restores
52groups including settings/defaults/jobs/Error Logs/ToDos/sync rows and discards
12native after-commit callbacks without queue execution. The new536576-byte private
output file is retained explicitly; rollback does not remove filesystem effects.
No commit or external connector, scheduler PAUSED throughout. This does not prove
enabled first-upgrade preservation or committed scheduler/RQ snapshot execution.

The broader Workspace browser subsequently reaches37desktop and six mobile pages,
with zero JS errors and all57preservation groups exact. Its strict HTTP gate
FAILS one native Bank Balance417: this synthetic site has no Bank account and
the chart's filters are empty. The failure stays; this is not zero-error browser
clearance. No accounting defaults or chart settings are changed. Earlier QA
failures used the launcher without navigating, a save-only property instead of
the rendered page and an incorrect canonical-route expectation; all are retained.

Native missing-company and missing-bank refusals independently characterize that
417. A separate diagnostic using chart_name/no_cache exposes a native Document
argument-shape TypeError. A private decorator proposal converts a callable as_dict
before the existing preview path;10bounded checks cover chart-name, serialized
preview, native/plain mappings and normal cache input. Native source stays exact.
Initial diagnostic/proposal observations remain. Successful chart data and other
decorator consumers are not cleared by these empty-configuration checks.

Committed snapshot RQ copy subsequently passes native submit, after-commit enqueue,
copy and no-pending follow-up through two native jobs, with exact15×20source
readback. All50preservation groups and original sync rows remain exact; one new
submitted sync/item each and its private file are retained. Only native long-queue
resolution is adapted to a dedicated private queue in parent/horse; native method,
arguments and transactions stay active. General queue IDs remain exact, no settings
mutation and scheduler stays PAUSED. Initial custom-queue validation failure
preceded fixture creation. Enabled first-upgrade and unattended periodic report
selection remain separate gates; do not replay the creator.

The expanded private no-cache proposal also preserves caller filters/date inputs,
which the native branch drops. All seven installed decorator consumers pass four
input shapes (28checks), with exact native-body results and unchanged forwarded
arguments. The account timeline uses an explicitly selected permitted Cash account;
no bank/default changes. Fourteen authenticated HTTP results and seven Guest403
refusals pass through native whitelist/type validation in an owned proposal server.
All62preservation groups and native source hashes stay exact. The first raw-date
fixture failure and the initial Guest probe's reused authenticated Request cookie
are retained QA failures; the final Guest requests are newly constructed without
cookies. Proposal code exists only in private artifacts/server memory. These are
current synthetic/mostly-empty rows, not populated/all-role/normal-cache clearance.

Subsequent normal-cache characterization compares42native/v3 outcomes across
seven consumers/three actors and miss/refresh paths, with65groups exact. A seeded
unique private cache key exposes an inherited branch risk: cached payloads return
before native consumer permissions or filter/date inputs. The key is removed;
no native cache writer or production exploit is established. The private v4
proposal recomputes through native consumer bodies and forwards preview data.
It passes28no-cache shapes,42normal/refresh comparisons and36populated native
Count previews over existing15ToDo rows, two filters/two shapes/three paths/three
actors. The populated preview preserves56groups;14authenticated HTTP results
and seven Guest refusals also pass. Normal-path probes use native read_only to
suppress last-synced queue writes, retaining native permissions. These remain
private proposal checks. Lending's separate filter-reset/raw-aggregate source
finding remains open; empty-data parity does not clear its company/role scope.

The populated v4 HTTP gate then passes18requests: two filters and three paths
for Administrator/auditor/Guest, with exact native body data or native whitelist
denials. A uniquely seeded stale cache payload is never returned. Server memory
alone applies v4 plus native read_only enqueue suppression; whitelist/type checks
remain active. All55strict preservation groups are exact. Every User row/column
also stays exact except source-reviewed login metadata (last_login/last_ip/
last_active) for the two authenticated actors. General queue IDs are unchanged;
seeded key removed and owned server stopped. Native Sessions.start commits login
metadata; the QA driver does not commit. The initial preview-ID/hash mismatch
and later strict full-User metadata failure are retained. The final verifier
compares the exact current preview body and all User columns with a bounded,
source-reviewed native metadata allowance; it does not exclude the User table.

Separate native Lending traces confirm its securities chart executes two raw
aggregates without a company predicate despite an explicit absent-company filter,
for Administrator and a role without native assignment read. Native body and v4
produce the same empty data;61groups remain exact. No fixtures/grants/commits.
This is an OPEN scope gate, not a populated disclosure or permission PASS.

The follow-up PRIVATE Lending candidate passes27native empty-data/denial/input
checks with61groups exact. A separate rollback-only populated run passes12exact
results and four native cross-company denials using a new scoped Loan Reporter
with Accounts User/Dashboard Manager. Original native chart ACL and row-limit
refusals also pass. Both companies contain distinct synthetic quantities/prices;
the unchanged native chart combines them despite the supplied company filter,
while the proposal returns each company's exact expected values. All68groups,
including encrypted Auth, roles, User Permissions, naming series and accounting/
settings rows, restore exactly. No commits or after-commit callback execution.
All fixture documents use native insert validation and roll back; draft rows
with chart-consumed statuses do not certify a submitted lending workflow.
Initial fixture/native-permission/mandatory-field and QA callback-counter failures
are retained. No native/shared source changes or deployment authorization.
These were initial v1 observations. Subsequent complete-scope checks below narrow
HTTP, bounded scale and partial-visibility gaps without full Lending clearance.

Native report-driven snapshot selection/copy passes on the retained synthetic
ledger fixture. Six real report references deduplicate to GL Entry and Payment
Ledger Entry;54rows and every consumed column/value match. Native latest-complete
lookup and no-pending repeat pass. Rollback restores58groups, including all source
rows, sync rows and report-selection metadata;11after-commit callbacks are
discarded and general queue IDs remain exact. Only a pre-write namespace/file
guard wraps schema creation; native selection and copy code stay active. Two new
private output files remain retained. No settings mutation, commit, queue work
or scheduler activation; unattended periodic execution and enabled first-upgrade
preservation are separate gates. Never replay this completed creator.


### Private Lending complete-scope candidate follow-up

Final private v5 passes27empty/input/role checks and20populated comparisons or
refusals. Actual native User Permissions on price, assignment and release records
make the original v1 candidate report125,105 or196 instead of the complete175.
V5 refuses each partial scope before source data queries; Administrator and a
company-scoped Loan Reporter return175 through all four paths. All68preservation
groups restore exactly, including Auth/users/grants/financials/settings. Its
conservative policy permits company-only User Permissions, requires unconditional
source read and refuses source permission hooks/query scripts. It also checks
consumed scalar/table fields and masks with native permission metadata. The
initial preflight failure is retained: Frappe exempts Administrator and separates
table fields from its scalar field list; the final candidate follows those rules.
This does not constitute negative runtime coverage for every field/mask/hook rule.

Owned HTTP passes21checks: saved chart or serialized saved preview, no-cache/
normal/refresh, Administrator/auditor/cookie-isolated Guest and three invalid
chart/scope refusals. Saved chart ACL and source validation stay active. All62
strict groups preserve; all User columns preserve except reviewed native login
metadata for two authenticated actors. General queue IDs and native sources are
unchanged. Native login commits audit metadata; the QA driver does not commit.
HTTP data is empty; populated HTTP is a separate remaining gate.

A new native rollback fixture with256parents/256children passes eight exact
results across two actors/four paths:526–530SQL calls,0.144–0.237seconds per call.
All68groups restore and268after-commit callbacks are discarded. Native insert
validation remains active, commits are denied and all new records roll back.
These draft status-shaped rows do not test submitted loans or the maximum5000row
boundary. The30second/5000query probe ceilings are explicit QA budgets, not a
production SLA. No native/shared files, original grants or production settings
change; every prior candidate/result remains retained privately.


### Native Lending policy negatives and populated HTTP

The final private v5 candidate now passes28actual native policy refusals: scalar,
table and child permlevel restrictions, three field masks and owner-only source
read, each through body/no-cache/normal/refresh. All refuse before source queries;
normal native access succeeds before and after the changes. Rollback restores all
75groups (including native metadata, setters, permissions and financials) and exact
effective metadata. New Property Setters require no matching existing row; new
Custom DocPerm rows require no existing custom grants. Existing definitions are
never replaced. No permission mock, commit, submitted workflow or deployment.
Initial callback-count failure remains preserved with exact rollback: native cache
rollback hooks can add new after-commit cache hooks. The final harness records and
discards those callbacks, including50from restoration, without executing jobs.

A separate owned HTTP run passes21checks with native validated fixtures created
inside each Administrator GET transaction, then rolled back before response. Six
exact populated results cover saved name/serialized saved preview across three
paths; the second company's larger quantity is excluded. Twelve auditor/Guest
refusals and three invalid chart/scope refusals also pass. All nine Admin request
transactions preserve68groups exactly and discard fixture callbacks. The driver
preserves62strict groups plus every User column except source-reviewed native
login metadata for the two authenticated actors; general queue IDs and native
sources remain exact. This proves populated Administrator HTTP, not populated
company-scoped nonAdmin HTTP. All owners ended. Source permission hooks/scripts,
submitted lending lifecycle and wider installed-app authorization remain open.


### Lending maximum boundary and batched candidate

The original private v5 returns all eight exact results at5000parents/5000children
and refuses a5001st child through four paths, preserving68groups. Its10014–10018
SQL calls exceed the existing <5000query budget;2.708–4.376seconds remain below the
30second ceiling. This is retained as correctness/overflow evidence and a query
budget miss, not a performance pass.

A separate private v6 batches native permission-filtered parent and child lists,
limits children to those authorized parent names/type/field, reconstructs native
Documents and retains each Document.check_permission. It uses no elevated list,
raw child SQL or native/shared source changes. V6 passes20populated/partial-scope
and28native field/mask/owner checks after changing the load path. The actual
maximum test passes eight exact results using17–21SQL calls/0.418–1.591seconds
across two actors/four paths, plus four actual5001child overflow refusals. All
68groups restore exactly;5013fixture callbacks are discarded without execution.
These are native validated draft status-shaped fixtures, not submitted loans or
a production SLA. All original failures and prior proposals remain retained.


Final v6 follow-ons PASS32actual native Permission Query metadata refusals across
four sources/two actors/four paths,27empty/input/role checks and21populated HTTP
checks. Native validated temporary Server Script rows are recognized by the native
script map; refusal precedes script execution/source queries. No script executes
and no configuration enables scripting. All77groups and the original script map
restore exactly. This covers permission-script metadata policy, not application
permission-hook behavior. Final HTTP again preserves68groups for every populated
fixture transaction,62strict driver groups plus every other User column, and
unchanged queues/sources. Native login audit metadata is the sole User allowance.
All sequential processes exit0 and web ownership ends. Company-scoped nonAdmin
populated HTTP, native app hooks and submitted lifecycle remain separate gates.

### Scoped populated HTTP and submitted collateral follow-up

The v6 private proposal now passes33HTTP checks:12exact populated results for
Administrator and a native company-scoped Loan Reporter,12auditor/Guest403s,
six scoped-reporter cross-company403s and three invalid chart/scope417s. Named
saved charts and serialized saved previews cover no-cache, normal and refresh.
The scoped actor has Company-only User Permission, native source roles and no
System Manager role; requests restore that authenticated actor before candidate
execution. Fixture preparation uses Administrator only inside the owned harness.
All21qualifying request transactions roll back their eight native documents and
preserve68groups. The driver preserves62strict groups, every other User column
and general queue IDs. Native login metadata changes for three authenticated
actors are explicitly reviewed, not blanket-excluded. One dedicated private
identity/chart is retained for reuse: native insertion preserves all old rows in
71groups, permits only enumerated new identity/grant/audit rows and discards nine
callbacks. Never replay its creator. Initial Has Role/Comment harness failures
remain retained; neither failed attempt committed.

Read-only installed-policy inventory covers11apps and151actual hook entries with
callable/source hashes. None of the four Lending source types currently declares
an application permission hook or permission-query script. Sixteen separate
branch-integration checks use the actual installed Company has_permission and
Dashboard permission_query_conditions policies by adding those types ONLY to the
private candidate's source declaration. Both actors/four paths refuse before
Lending source queries;77groups restore exactly. The native registry, permission
APIs and hook callables are unchanged. This is not actual Lending-hook activation
or wildcard-hook certification.

Native submitted no-loan collateral on v6 passes36checks through four paths:
draft requested assignments are excluded; native submission pledges collateral;
submitted requested releases are excluded; native approval reduces quantities;
cancellation restores/excludes the expected amounts. Two new synthetic applicants
keep sanctioned-limit changes independent of existing identities. The restricted
reporter receives only its company's exact result. The unchanged native chart
instead combines both companies even on genuinely submitted collateral. All1119
database tables plus site configuration (1120groups) match after rollback;50
callbacks are discarded. Commits, external email and enqueue are denied; native
validation and permissions run. This covers no-loan collateral, not a submitted
Loan/disbursement/repayment or HTTP lifecycle. Native/shared files stay exact.

### Maximum price boundary and private v7

The5000child test did not cover5000price records. A new native validated fixture
uses5000nonoverlapping intervals for one security. V6 returns the correct latest
price but performs5015SQL calls/2.628seconds, missing the existing <5000query
budget. That observation is retained separately from the earlier child result.
Private v7 extends the existing bounded native Document reconstruction to prices,
retaining each read check and native valid_from-descending/name-ascending order.
Eight exact results across two actors/four paths use12–18SQL calls and
0.362–4.422seconds, within the unchanged query/time ceilings. Eight actual5001
price-overflow refusals also pass. All1119database tables and site configuration
restore exactly;5005callbacks are discarded. No commit, message, enqueue or
native/shared source mutation occurs. These bounded QA ceilings are not a product
SLA. Subsequent v7 regression results are recorded separately; this test alone
is not adoption, full lifecycle or installed-app security clearance.

Final sequential v7 regression passes20populated/partial-visibility checks,
28native field/mask/owner checks,27empty/input/role checks,36submitted no-loan
collateral checks and33scoped populated HTTP checks; all five process exits are0.
The same native metadata, per-request rollback and bounded login allowances apply.
Submitted collateral again preserves all1119tables plus configuration; HTTP
preserves68groups per fixture request and62strict driver groups plus all other
User columns. All owners ended; loopback HTTP is free. Neither native/shared
sources nor production settings/packages/services change. Prior observations and
failures are retained; no stable release or candidate adoption is inferred.

The private loan-linked collateral continuation passes52 chart checks while native
secured demand loans progress through sanction, pledge, disbursement, partial
normal repayment, approved release and cancellation. Two companies use distinct
fresh applicants/products; original rows in all1119database tables plus site
configuration match after rollback. Six native after-commit job registrations
remain unexecuted;129callbacks are discarded and general queue IDs stay exact.
Native test/import flags remain false; permissions and validation stay active.
The initial duplicate product-name fixture failure is retained with exact rollback.
Loan accounting stays at its existing OFF state, so GL posting, interest-bearing/
term loans, deferred job execution and complete lifecycle coverage remain open.
No production setting change, source adoption or final-release clearance follows.

A separate static filelock inventory reads24541Python sources across eleven app
roots and site-packages. All62literal matches parse and hash-verify;13external
filelock-named imports classify as11actual package imports (seven non-test/four
test) plus two independent Whoosh modules. Native lowercase synchronization
wrappers are included in the second inventory. All302Insights Python sources
outside node_modules match the refreshed overlay; an initial comparison failure
including a changed Node dependency's Python example is retained. No scanned
module executes, no lock/model/network/package mutation occurs and no advisory
count is reduced. Dynamic/indirect consumers and actual runtime paths stay open.

A separate accounting-enabled private gate passes28chart checks and four native
GL posting/reversal checks. ONE NEW transactional company enables loan accounting
and synchronous reversals; existing company settings remain exact. Native100-unit
disbursement and20-unit partial principal repayment balance per voucher/account;
native cancellation adds opposite entries and returns both balances to zero.
Collateral approval/cancellation and four restricted cross-company chart refusals
also pass. All1119tables plus site configuration restore exactly after rollback,
with general queue IDs unchanged and native test/import flags false. Commits,
messages and actual queue writes are denied; native deferred callbacks are
registered but discarded. No interest-bearing/term/multicurrency, async-reversal,
executed deferred-job, HTTP or full installed-app clearance is inferred.

A separate interest-bearing term-loan schedule gate passes:12monthly installments
match an independent Decimal oracle using actual days/365, whole-unit annuity EMI
and final-period residual settlement. Principal12000 and scheduled interest793.43
reconcile exactly. Native disbursement and synchronous cancellation have balanced
GL entries;28chart checks include four native restricted-company refusals. All1119
tables plus site configuration restore exactly after rollback. Only one new
transactional company enables accounting; native test/import flags remain false.
The initial fixed-monthly-interest oracle failure is retained with exact rollback.
This gate does not certify posted interest accrual, term repayment, multicurrency,
async reversals, executed deferred jobs or full installed-app compatibility.

A further native daily-accrual gate passes36chart checks and six GL checks. A new
transient company uses Daily accrual/Actual365 and separate accrued-interest and
income accounts. A loan booked yesterday generates two exact daily accruals;
a repeated native single-loan process adds none. Native cancellations produce
balanced opposite entries. All1119tables plus configuration restore exactly,
with general queues unchanged and callbacks discarded. This is bounded synchronous
accrual evidence; no term repayment or full installed-app clearance is inferred.
Same-day schedule selection remains open: date-only and second-precision midnight
cutoffs exclude the row, but microsecond midnight/end-of-day select it. Native SQL
uses IFNULL(posting_date) with a bound comparison. No native source is modified;
empty-accrual and diagnostic harness failures are retained with their exact scope.

First-EMI automatic demand/accrual reconciliation remains an OPEN gate: the native
first interest demand is118.36 while its month-end accrual is98.63;19.73 is absent.
Both strict failed runs preserve all1120groups and general queues exactly. A
separate explicit native accrual process completes that gap before repayment in
another bounded probe:36chart checks/ten GL checks pass, including exact first-EMI
principal947.64, interest118.36, full payment1066 and synchronous reversals. All
1119tables plus configuration restore exactly. This is a manual-catch-up lifecycle
proof, not a PASS for the original automatic path or later installments/settlement.

An unadopted PRIVATE two-line selector proposal passes sequential daily and monthly
checks:36chart/four GL checks for same-day accrual/repeat/future-schedule exclusion,
and36chart/ten GL checks for first-EMI accrual/demand/repeat/payment/reversal without
explicit catch-up. It uses a calendar-day upper bound on schedule posting and
includes the next payment date whose native accrued-interest boundary is the
current cutoff. Native financial calculations/permissions remain unchanged. Both
restore all1120groups and general queues exactly; the native selector is restored
and installed source hashes stay exact. No installed source is patched. Original
native failures remain open; this does not certify all dates, leap years, multiple
schedules, freezes, moratoria, settlement, async jobs or production adoption.


### Private accrual freeze company-boundary review

The unchanged native Loan freeze hook, with the private accrual selector, fails
on a synthetic company different from the user's default: it cancels the 3.95 daily
accrual, then its new accrual process inherits the default company and selects no
loan. Four retained failures/diagnostics restore all 1120database/configuration
groups and native general queues exactly. Native call/return/query observation
confirms the selector is never reached; defaults and permissions are unchanged.

A separate unadopted two-line hook proposal passes company=self.company on
freeze/unfreeze. Together with the earlier selector proposal, the same-day gate
passes 44 chart/six native GL checks, cancellation/recreation, frozen next-day
cutoff, unfreeze/repeat and two native freeze logs. All1120groups/queues restore
exactly;1389after-commit callbacks are discarded. The original hook/selector and
native source hashes restore exactly. No installed source changes or native
failure clearance is claimed. Separate later-day unfreeze catch-up PASS 44 chart/
eight GL checks verifies an additional 3.95 accrual and repeat/no-duplicate with
all 1120groups/queues/functions/sources exact; 1402 callbacks discarded. Its initial
fixture-cutoff error is retained with exact preservation. All new owners ended.

Native pure helper coverage passes 450 checks over 400 Gregorian years, Daily/Monthly
leap/month/year boundaries and explicit Actual365/Actual360/ActualActual daily
rates against Decimal. It opens no DB connection and does not prove persisted
selector/accounting behavior on those dates. Static inventory hashes 21 matching
sources among 338 native Lending Python files and records 130 named calls; eight of
ten non-test accrual-process calls omit an explicit company keyword. That static
observation does not establish runtime defects in the other callers. Full native
consumer authorization, multiple schedules, moratoria and settlement remain open.

### Private persisted calendar and moratorium boundaries

A new submitted native leap-year schedule passes408exact selector comparisons
against an independent date oracle: original native and unadopted PRIVATE selector,
Daily/Monthly cutoffs before/on/after installments and maturity, with and without
specific-disbursement filtering. 28chart/two GL checks pass; all1120database and
configuration groups/general queues restore exactly,1344callbacks discarded.
The original same-day exclusion is characterized and remains unresolved.

Separate native Actual/Actual accruals for Feb28/29/Mar1 2024 each equal3.93,
matching independent Decimal/366 and totaling11.79. Repeats create no duplicates;
all three cancellations produce exact balanced native reversals. 28chart/eight GL
checks pass, all1120groups/queues restore,1394callbacks discarded. A native fiscal
year is added only inside the rollback transaction because historical coverage
was absent. Existing settings and installed sources stay unchanged. This uses the
PRIVATE selector and cannot clear the original native selector failure.

Native two-month EMI and Principal moratorium schedules each pass472selector
comparisons,28chart/two GL checks and exact1120group/queue rollback. Each has14
monthly rows, zero principal through the specified moratorium end and total12000
principal. EMI rows have zero payment/interest during that interval; Principal rows
retain interest-only payment. The oracle distinguishes native EMI accrual-start
and ordinary Principal start, including leap/installment/maturity boundaries.
1344callbacks per process are discarded. This proves schedule/selector behavior,
not moratorium accrual posting, capitalization, repayment or full lifecycle.

All four owned processes exit0 and restore the original selector/source hashes.
No proposal adoption, production change, complete native-app security clearance or
Phase10 release is implied. Multiple disbursements/active schedules, settlement,
asynchronous jobs and the previously recorded release gates remain separate.

A separate sequential two-disbursement lifecycle passes40chart/six GL checks:
two6000native disbursements create an Outdated first schedule and Active second
schedule with12000principal. Private selection includes only the active schedule,
refuses selection through the old disbursement filter, and explicit native daily
accrual/repeat/reversal passes. Cancelling the second disbursement reactivates the
first schedule; cancelling both restores zero principal through native reversals.
All1120groups/general queues and native selector/source restore exactly;
1392callbacks discarded. Initial missing-Decimal-constant harness failure remains
retained with exact rollback. The corrected process exits0. This does not validate
the implicit disbursement accrual process's company forwarding, simultaneously
active/Line-of-Credit schedules, moratorium accounting or settlement.

### Private moratorium accounting and disbursement company gates

New Principal and EMI moratorium accounting probes use the existing unadopted
PRIVATE selector in owned memory, native financial/permission functions, actual
submissions and synchronous reversals. Principal accrues 3.93 on Feb28/29/Mar1 2024
against independent Decimal 12000×12%/366. EMI produces no accrual or accrual GL on
four pre-end cutoffs, including leap day and the day before its May28 boundary;
from that boundary three daily 3.93 entries total 11.79. Every cutoff is repeated
without duplicates. Each passes 28 chart/eight GL checks; all 1120 database/configuration
groups and general queue IDs restore exactly. Original selector/source hashes
restore; 1394 Principal/1418 EMI callbacks are discarded. Both owner processes exit 0.
No commit, real send or job executes; existing settings remain unchanged. This
narrows daily posting/suppression only; capitalization and repayment remain open.

A separate native second-disbursement gate FAILS with exact 1120 group/queue rollback:
the automatically created accrual process inherits a different default company,
so the first 6000 tranche receives no interest instead of independent Decimal 1.97.
The PRIVATE selector is already active, distinguishing this failure from its
known original date-boundary defect. No user/company default or permission changes.
The original failure is retained. A separate PRIVATE one-keyword on_submit
proposal forwards company=self.company, preserving the exact native method body
otherwise. In owned process memory, combined with the private selector, it passes
40 chart/eight GL checks: implicit first-tranche accrual 1.97 and native reversal,
subsequent 12000-principal accrual 3.95/repeat/reversal and schedule cancellation/
reactivation. All 1120 groups/queues/original functions/source hashes restore exactly;
1402 callbacks discarded, process exit 0. Installed/shared source stays unchanged.

Separate native permission coverage passes six refusals: the existing scoped
reporter, recovery auditor and Guest each call the native process helper with and
without explicit company. Native create/submit raises PermissionError and actual
process/accrual/GL counts remain unchanged. No new grant or permission replacement;
the internal helper is not whitelisted. The same private correction lifecycle also
passes 40 chart/eight GL checks, all 1120 groups/queues/functions/sources restore,
1402 callbacks discarded, process exit 0. This narrows those existing restricted
actors only; it does not prove loan-operator roles, every native caller/HTTP route,
capitalization/repayment, full installed-app security or production adoption.
All new QA owners have ended. Phase10 remains 90%, NOT RELEASED.
