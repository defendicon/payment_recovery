# Testing and verification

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
