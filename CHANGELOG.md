# Release history

## Phase 10 — unreleased

- Use the server business date for Customer 360 ledger/aging and Forecast Center
  performance defaults when the browser calendar is already on the next day.
- Dispose Forecast Center chart resize observers/listeners before refreshing,
  changing company or hiding the page. Disable native chart entry animation to
  prevent SVG-swap races when a mobile viewport resizes during initial rendering.
- Correct Customer360 Journal Entry Table field authorization; share the guarded
  table/child check with credit analytics.
- Exclude stale aging evidence from current KPI amounts while retaining freshness
  warnings and stored record counts. Delegate legacy APPLY to guarded coverage.
- Add durable scoped assessment health and failed-stage suppression without
  rewriting stored risk evidence; preserve nested partial job failures.
- Add native statement/export/cancellation, authenticated HTTP and named-browser
  checks, native invoice/payment aging lifecycle and independent allocation races.
- Isolate exact-total test customers from retained committed race/RQ fixtures.
- Correct legacy monitoring text that incorrectly claimed company sales blocking
  was OFF; document-stage policy remains authoritative.
- Reconcile superseded documentation and review bench dependency advisories.
  Final source/fresh/migration/deployment/version/tag gates remain open.
- Reject unsupported native currency/amount precision before recovery money
  calculations and active sales facts; preserve OFF sales, native settings and
  historical records. Validate the default receivable's company currency too.
- Record dependency applicability and a private candidate's API/audit evidence;
  supported framework remediation remains required before final release.
- Dismiss sales exception dialogs after rapid navigation during their opening
  transition and release their scoped route listeners on close.
- Bound customer-filtered operations permission scans to the selected customer,
  preserving native source checks and isolating nested read identity memos.
- Complete the native first-owner setup wizard without assigning its broad
  administrator the dedicated Master Reader role; preserve normal mixed-role
  rejections and existing user roles.
- Make fresh analytics and communication fixtures declare their required
  restricted actor and advanced-promise settings explicitly.
- Let guarded native QA select its private bench sites directory and exact
  per-role Redis databases, preserving the original defaults and socket checks.

## Phase 9 — released

- Add separate company sales policies with three document modes defaulting OFF.
- Add current native exposure, transaction locks, warning/block decisions,
  document/policy-bound maker-checker exceptions and full-rollback rejection audit.
- Cover native submission/update and status reopen through supported extensions;
  preserve native controllers/credit checks and reducing cancellation/return paths.
- Add guarded request/review forms and scoped current-position monitoring.
- Keep monitor facts in their authorized request snapshot while sales submissions
  retain current locks. Add bounded native decision history, visible Workspace
  links and authorized company initialization before native report refresh.
- Remove a duplicated analytics identity capability lookup while retaining native
  per-source enablement checks, fresh mutation checks and execution-local scope.
- Verify native partial billing/amendment, workflow/import/update/bulk/status
  paths and independent current-draft/one-time-exception races in isolated QA.
- Complete ordered29-module isolated gate, six migrations and fresh installation
  pass. Selected production migration/build/cache/graceful reload/assets pass.
  Owner settings/financial values preserved; exact independently attributed native
  draft saves, GL name finalization and scheduler timestamps are recorded privately.
  No production policy creation or activation.

## Phase 8 — released

- Add native additional-company configuration with all activation flags OFF, exact
  account/currency validation, immutable identity and native scoped permissions.
- Retain the existing Single as the default company's only editable source; no
  owner-value copying, financial writes or default activation during migration.
- Add execution-local authorized company scope and constrained selector metadata.
- Verify unit/native/HTTP/race/migration/native-form foundation gates privately.
- Wire exact settings resolution, native account/credit/forecast/communication reads,
  explicit forecast API company arguments and authorized analytics company filters.
- Reject malformed child/allocation/communication account bindings and legacy shares.
  Key report scope identities by user/company and discard them after each execution.
- Stamp additional-company sync metadata on its configuration, preserving the Single;
  callbacks/outbox resolve settings from their own policy/account company.
- Add company transaction/lock dispatchers for seven existing schedules; durable
  child-job company bindings, named-user scope and bounded transaction-owner retry.
- Preserve InnoDB conflicts across recurring/allocation/lifecycle savepoint cleanup.
- Add Forecast Center company selection with stale-response/confirmation/retry guards,
  clearing cached figures before permission revalidation.
- Avoid additional-only Desk boot failure on default Single permission probes;
  retain native denial/forged-save/legacy-share protection and add company-aware
  Settings sidebar navigation.
- Add native consolidated collections/portfolio/commitment comparisons and separate
  currency summaries; no FX or mixed-currency grand total.
- Enforce immutable native company/customer/key identity and composite uniqueness,
  with migration preflight and no rewriting of existing account keys or history.
- Add Customer360/embedded and Recovery/Credit/Advanced/Assignment/Communication
  company selection, explicit requests, stale-controller/dialog guards and cached
  permission reauthorization. Preserve a native initial Single setup route.
- Complete isolated/fresh/repeated migration and selected production deployment
  gates pass; owner settings, accounting contents, keys/history and activation
  states are preserved. Release evidence synchronized at `49920c4`.

## Phase 7 — released

- Added scoped native collection and operational Script Reports in source.
- Added Decimal metric/filter contracts, historical receipt attribution, confirmed
  purpose partitioning, bounded pagination and source overflow rejection.
- Added current commitment, communication, escalation SLA, assessed risk and
  financial review metrics with separate financial/time definitions.
- Retained source-native reads and native export denials. Added guarded synthetic
  integration and browser checks; corrected report defaults at timezone boundaries.
- Added native portfolio aging/workload/pipeline and forecast/target observation
  reports; recurring reconciliation, advances, allocation/reversal and credit
  decision history adapters, with separate cash/application/observation definitions.
- Reduced a measured 250-promise read from 28,101 SQL queries to 633 using
  execution-local account-scope memoization. Native checks remain; scope is discarded
  after every execution, and assignment/user revocation is tested between reads.
- Added workspace report shortcuts, broader loopback role/API/export/Guest tests,
  populated/mobile browser coverage and repeated isolated migration checks.
- Added current effective credit positions with complete native financial/approval
  source visibility, existing temporary/hold policy semantics and a 100-account cap.
- Full phase release gates are tracked in
  [Development status](docs/DEVELOPMENT_STATUS.md). Selected production migration,
  build/cache/graceful reload and read-only accounting/settings/permission gates pass.
  All existing feature flags remain unchanged; no communication policy or real sends.

## 2026-12-04 — UI/UX consolidation milestone

- Reusable customer autocomplete inspired by POS Awesome interaction.
- Compact live search with debouncing and stale-response protection.
- Permission-aware customer contact search.
- Consolidated Customer Workspace with grouped navigation.
- Shared recovery and credit workspace controllers.
- Integrated existing financial and operational dialogs.
- Scoped design system and checkbox rendering corrections.
- Six sidebar sections with compact navigation labels.
- Improved workspace home shortcuts.
- Resolved conflicting Custom Sidebar configuration.
- Successful migration, asset build and web-service restart.
- Operator-reported browser verification: 10 of 10 checks passed.

Existing feature activation settings and ERPNext accounting boundaries
remain unchanged by the UI consolidation.

This is a development milestone, not unrestricted production certification.

This records development milestones, not semantic-version releases.

## 2026-12-01 — `29ffc70`
- Customer 360 General Ledger: strict posting-date balances, source permissions, pagination and voucher filtering.
- Native and historical reconciliation, including separately verified future opening-entry adjustments.
- PDF, XLSX and print preview; authenticated browser Blob downloads.

## 2026-12-01 — `c3fded1`
- Aging risk intelligence, independent voucher verification and sales return support.
- Guarded risk lifecycle, scheduler integration, freshness metadata and management alert integration.

## 2026-12-01 — `3586b46`
- Advanced receivable aging and Customer 360 aging interface.

## Earlier milestones
- Recovery accounts, follow-ups, one-time commitments, assignment and reminder automation.
- Credit exposure monitoring, permanent and temporary approval requests, hold/release workflows and risk register.
- Customer 360 financial and operational sections.

Multiple/recurring commitments were audited but deferred without implementation. See [limitations](docs/LIMITATIONS.md) for outstanding validation.

<!-- PHASE4_V2_DOCUMENTATION -->
## 2026-12-03 — Phase 4 V2 development milestone

Added advanced commitments, recurring agreements, installment generation,
purpose-aware allocation, confirmed advances, lifecycle approvals,
schedule revision, financial reviews and Advanced Recovery Center.

Added scoped master access, document-sharing protections, financial
current-read locking and six reproducible database indexes.

Verified native ERPNext payment submission, cancellation, amendment,
scheduler-driven reversal, fixed invoice advance generation and
actual zero-outstanding invoice settlement using rollback-only
integration transactions.

Verified scheduler registration and disabled-state RQ execution.

Preserved existing Phase 1–3 records and accounting behavior.

Advanced production features remain disabled in the verified deployment.
See TESTING and LIMITATIONS for validation boundaries.

Known frontend usability and rendering issues are scheduled for
repository-wide UI/UX consolidation before Phase 5.

<!-- PHASE5_HARDENING -->
## 2026-12-04 — Phase 5 forecasting release

Adds transactional append-only snapshot retention evidence, settings validation and missing-value default patch, guarded immutable assignment history, restricted-user permission fixes, unified manual/scheduled snapshot deduplication and synthetic regression tests. Forecasting passed the isolated integration and browser release gates. No production feature activation is included.

Phase 5 continuation fixes: bounded scheduler transaction retries for wrapped
MariaDB conflicts, safe whole-request snapshot retries, and preservation of
deadlock errors when InnoDB has removed service savepoints. Durable QA now
includes independent-session target/snapshot/assignment races, restricted HTTP
roles and scopes, real RQ fork/retry, receipt/cancellation accounting checksums,
retention batch/cutoff/corruption, and populated Forecast Center/Customer 360.
Release review, Git synchronization, verified backup, migration/build/reload
and production checks passed. Existing accounting/settings content is unchanged
and all forecasting flags remain OFF. See docs/DEVELOPMENT_STATUS.md.

## 2026-12-04 — Phase 6 communication and escalation release

Adds scoped approved text templates, encrypted native-contact consent, manual
preview/draft/compose/response/cancellation, independent escalation lifecycle,
source-derived event rules and bounded internal reminders. Adds transaction-owned
outbox claims, mock adapter interface, explicit rejection backoff, unknown-acceptance
holds and signed callbacks with durable replay evidence. Dedicated native Contact
read/select is constrained to every linked party's current recovery scope.
Communication Center, consent/forms, filters, customer/promise navigation and mobile
verification are included. Automation defaults OFF; no live provider is installed.
Implementation `f06cae7` synchronized and deployed after supported verified backup.
Fresh install, four upgrade migrations, 77 Python/26 Node, workflow11/outbox12,
independent races5/HTTP7, actual RQ and populated browser gates pass. Production
accounting contents, user assignments, prior Contact rights, owner configuration
and flags are preserved; only normal existing sync timestamps advanced. App build,
cache clear, fresh graceful worker/web/scheduler processes and four source-matching
nginx assets pass. No policy/activation or real messages. See development status
and communication guides for limitations and Phase 7 continuation.
