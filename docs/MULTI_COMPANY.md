# Multi-company management — Phase 8 released

Implementation `8dbd367` and release evidence through `49920c4` are synchronized.
The default company retains its authoritative Single; additional-company settings,
scoped APIs/native reads/reports/jobs, all operational selectors and separate-currency
consolidation have passed the recorded isolated and selected production release gates.
No additional production configuration or feature activation was introduced. See
DEVELOPMENT_STATUS for detailed evidence and remaining product-wide limitations.

## Completed source audit

At the Phase 7 release boundary, an AST scan excluding tests found 68 calls to
`get_settings()` across 38 Python modules, plus 12 direct Single reads across seven
modules. The settings schema contains 68 fields including layout fields. A change
to `recovery.get_settings()` alone cannot provide multi-company authorization.

| Boundary | Actual source and required change |
|---|---|
| Configuration | `recovery.py` reads the Single and validates a leaf Receivable account against its company. Add an explicit company registry/resolver while retaining default compatibility and owner values. |
| Native account scope | `security/document_access.py` reads the Single company directly. List/document access must cover registered, natively permitted companies and current account assignment. Execution-local scope memo keys must remain valid across company contexts. |
| Credit scope | `credit/access.py` assumes one allowed company. Approval, temporary and hold queries/documents must validate their own configured company and customer. |
| Forecast scope | `forecasting/access.py` compares targets/snapshots to the Single. Preserve full-company immutable snapshot scope, company-scoped target overlap and retention audit. |
| Communication scope | `communication/access.py` directly resolves the Single for configuration, native lists and new documents. Signed callback binding and outbox claims must resolve the policy company without guessing the default. |
| Automation | Recovery and credit schedulers read the Single directly; forecasting, recurrence, matching and communication use the default resolver. Iterate configured companies with isolated transaction failures, scoped locks and explicit job arguments. |
| Financial services | Accounting/customer/receipt/agreement/allocation/advance services already carry company fields, but resolve default settings. Require company-exact references even when one customer belongs to multiple companies. |
| Reports/UI | Analytics filters currently reject a company different from the Single. Desk selectors, Customer 360, native forms and shared panels need a constrained company source and stale-response guards after switching company. |

The declared unique field is `recovery_key`; balance sync constructs it with a
company/customer pipe delimiter while synthetic fixtures also use other delimiters.
The declared `(company, customer)` lookup index is nonunique and the native account
controller currently has no identity validator. Final Phase8 review must inspect
actual constraints/duplicates and enforce one account per pair without rewriting
owner keys or deleting history. Do not replace this with customer-only uniqueness. Communication policies already
have a unique Company field. Targets/snapshots use their existing scoped locking
and integrity rules; do not infer a global uniqueness constraint from field names.

## Implemented selection contract

`configuration/policy.py` currently supplies only site-free selection/binding rules:
explicit company, execution context, then legacy default. A conflict with an active
execution scope fails; malformed explicit input never silently becomes the default.
Account metadata must identify a leaf Receivable account in exactly that company.
Selection/context tests pass. `configuration/context.py` isolates company identity
per execution, restores nested/error state and rejects conflicting nested scopes.
Independent async executions retain separate identities. Settings/native read scopes and forecast/report entry points use this authorization; queued work must pass explicit company arguments.
Selection alone never grants native Company, customer or account access.

## Required implementation and release boundaries

Create company-scoped configuration using existing settings field definitions and
validated account/currency bindings. The default company's existing owner settings
and disabled flags must survive migration exactly. Resolve a single authoritative
source for default-company edits and legacy API reads; do not leave two independently
editable copies that drift. New company settings and automation require explicit
configuration and must not inherit an unrelated company's activation state.

Audit all native controllers and entry points, including document creation through
REST/import and queued work. An explicit unavailable/unauthorized company must fail,
never fall back. Native lists may include only registered companies permitted to
the user; shares and guessed IDs confer no alternate scope. Company contexts must
reset on every return/error and must never be inferred from mutable global state.

Keep currencies separate in consolidated views. Do not add cross-currency cash,
limits or forecast totals without an explicit conversion policy. Snapshot/target
history, callback credentials, consent, templates, idempotency and retention stay
company-exact. Scheduler commits/retries must remain transaction-owned per company.

Release requires same-customer/two-company fixtures, restricted native/API/report/
export/share tests, separate-currency totals, genuine independent races and enabled
private RQ/browser tests, legacy upgrade/fresh install/repeated migration, all phase
docs, reviewed Git synchronization and verified selected production deployment.
Production activation remains an owner decision. No Phase 9 before Phase 8 release.

## Native configuration foundation

`Recovery Company Settings` stores additional-company settings with Company-unique
identity. The registry includes the legacy Single directly for its default company;
upgrading requires no owner-data copy, preserves every Single value and avoids two
editable authorities. A default-company configuration cannot be inserted separately,
and the Single cannot be rebound onto an existing additional-company configuration.
Both validators lock the current Single identity before checking registration;
transaction owners retain responsibility for full conflict rollback/retry.

Additional-company fields preserve the existing field types/options. All automation
activation flags default OFF, including legacy credit notification/register flags.
Native configuration requires manage_settings, native Company permission and standard
DocType permissions. Legacy shares fail closed for list/direct access. Identity is
immutable, direct db_set is denied, and records are retained instead of deleted.
The account must be a company-exact leaf Receivable in company currency. Configured
users must be enabled; thresholds, day ranges, flags and aging settings are validated.
Cross-currency receivable accounts remain unsupported; separate companies may have
different currencies. No cross-currency monetary total is introduced.

`configuration.registry.read_settings` is an internal resolver, not authorization.
`configuration.scope.authorized_company` combines registry identity, capabilities,
native Company permission and execution-local scope, restoring context after errors.
The GET `payment_recovery.configuration.api.get_companies` returns only permitted
company names/currencies/default identity. It never returns settings or financial
amounts and hides the default identity when that company is unauthorized.

113 site-free tests, 26 Node regressions, nine native DB cases, two independent
configuration races, three authenticated HTTP cases and the native configuration
browser PASS. Existing analytics16/forecasting9 regressions PASS. Four isolated
migrations preserve all raw owner settings and six accounting table contents.
The stale default editor must rollback/retry its full transaction after MariaDB1020
before receiving the duplicate-source denial; validation never owns that retry.
Run shared database suites sequentially. Full operational Phase8 gates remain ahead.


## Operational read and forecast integration (released)

The internal settings resolver now uses the registry. Native account/child/allocation,
credit, forecast and communication read hooks constrain registered/native companies
and active execution scope. Company/customer/account bindings are checked in both
lists and direct reads; recovery/credit legacy shares fail closed. Business account
checks without explicit context retain default-company behavior so a guessed ID
cannot silently select another company's business settings.

Forecast API optional `company` is explicit in Python signatures (including Frappe
argument filtering), authorized before execution and reset on every return/error.
Omitted company means context/default, with no fallback when default is unauthorized.
Native target validation selects its own authorized company. Analytics company filters
scope all four report runners. Every result retains its own currency; consolidated
views are now implemented under QA. Report-only scope identity/share memos include user/company,
reset on nested/error exit and never memoize financial values or mutation reads.

Additional-company balance sync updates its own settings metadata, never the Single.
Outbox and signed callbacks resolve account/policy company settings; remaining job
iteration and locks now have isolated QA; comprehensive reference paths remain under review. No claim
all operational APIs or company jobs are ready. See DEVELOPMENT_STATUS for exact
current test results and remaining release gates.

The default Single also requires native scope to its persisted and proposed company.
Additional-only managers use their native company settings form; they cannot read or
rebind the default Single, including a forged ignore_permissions save. Legacy Single
shares fail closed. Controller authorization does not depend on the new table.

## Company jobs, Forecast Center and consolidation — released

Seven schedules now dispatch through configuration.jobs with independent company
transactions and site/company locks. Durable child arguments bind to their stored
source; legacy jobs infer source identity before flags/settings. Named scheduler
users retain native scope. Whole-transaction retry is confined to job owners and
never replays communication transport. Failed business units roll back before
separate sanitized failure evidence is committed. Other companies continue and
PARTIAL_FAILURE remains observable. Supported migration removes old job methods.

Forecast Center has controller-local permitted company selection, explicit request
arguments, currency/context refresh, its own settings route and stale response/
confirmation/retry guards. Other Desk/embedded pages now have company selection and private browser evidence;
see the current status for remaining security and release gates.
Recovery Consolidated Analytics reuses collections/portfolio/commitment runners,
authorizes every selected company and separates all currency summaries. Native
export rights remain active; disabled rows expose only availability metadata.
There is no FX conversion or mixed-currency grand total. See DEVELOPMENT_STATUS
for exact regression evidence, fresh install and outstanding release gates.

## Recovery account identity — released

Company/customer pairs have a native composite unique constraint in addition to the
legacy unique recovery key. Migration preflight stops on duplicate or incomplete
identities and reports only counts. It never deletes, merges, renames or rewrites
accounts or keys. Resolve any such gate through a separately reviewed data decision.
The existing nonunique lookup index is retained. Repeated migration verifies the
exact constraint in the current database, including when several sites share a server.
Native save, ignored validation and db_set cannot change an existing company, customer
or recovery key. New accounts without a supplied key receive a bounded digest of the
structured company/customer pair; all existing delimiter formats remain valid.

## Customer and operational company selection — released

Customer 360, Recovery Center, Credit Management, Advanced Recovery and Assignment
Manager now select from authorized company metadata. Customer 360 passes its company
to ledger/aging/export and embedded recovery, forecast, advanced and credit panels.
Operational centers create a new controller for each selected company. Page hiding
or selection invalidates old requests and dialogs; cached amounts clear before fresh
metadata authorization. Navigation carries the selected company and Recovery Center
opens that company's settings authority. Communication Center separately selects a
company and invalidates old context/drafts on switches; native form navigation carries
the source document company. Administrator and additional-only named-session Chromium checks PASS across these
views, including stale Customer360 profile/cached-return cases and mobile. Initial
empty-registry setup metadata/native write are verified on a genuinely fresh site.
Full Phase8 release/deployment gates pass; detailed preservation evidence is in DEVELOPMENT_STATUS.
