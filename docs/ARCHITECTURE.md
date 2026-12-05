# Architecture

A standalone Frappe app with native Desk workspace, sidebar, dock and pages. ERPNext GL, Payment Ledger, sales and payment documents remain authoritative. No separate accounting ledger is posted by this app.

| Layer | Main modules |
|---|---|
| Recovery | recovery.py, followup.py, dashboard.py, payment_matching.py |
| Assignment and reminders | assignment-related modules, notifications.py, team_notifications.py, whatsapp.py |
| Access | security/roles.py, policies.py, document_access.py |
| Credit | credit/exposure.py, profile.py, approval.py, temporary.py, hold.py, policy.py, api.py |
| Risk | credit/risk.py, register.py, risk_api.py, alerts.py, scheduler.py |
| Aging | customer360/aging.py, credit/aging_*.py |
| Customer 360 | customer360/api.py |
| GL | customer360/ledger.py, ledger_api.py, ledger_reconciliation.py, ledger_export.py |

## Persistent documents
Payment Recovery Settings (Single); Customer Recovery Account (company/customer key); Payment Recovery Follow-up; Customer Payment Commitment; Recovery Payment Allocation; Recovery Assignment Log; Credit Limit Request; Temporary Credit Request; Credit Hold Request; Credit Risk Register (unique hashed company/customer/risk code).

Recovery account links establish operational scope; commitments link to source follow-up; allocations reference commitment and Payment Entry. Existing unique payment-entry allocation constraint prevents split allocations. Credit requests preserve decision history; permanent approvals underpin temporary facilities. Risk register tracks lifecycle with stable key and detection timestamps.

## Data flow
ERPNext accounting → scoped balance/exposure/aging reads → operational profile and risk evaluation → guarded register updates → alerts and dashboard. Ledger and exports read authoritative GL rows with permissions and date boundaries. All financial views are read-only with respect to source accounting transactions.

<!-- PHASE4_V2_DOCUMENTATION -->
## Advanced commitment architecture

The commitments package separates financial responsibilities:

| Module | Responsibility |
| --- | --- |
| service | Commitment validation and reservations |
| agreements | Recurring agreement configuration and approval |
| schedule | Deterministic installment schedules |
| generation | Due installment creation and reconciliation |
| allocation | Payment capacity, allocation and reversal |
| instructions | Explicit payment purpose confirmation |
| advance | Confirmed advance planning and utilization |
| lifecycle | Controlled financial change requests |
| schedule_revision | Successor agreement creation |
| review | Persistent financial review records |
| matching_scheduler | Scheduled financial reconciliation |
| center | Scoped operational register APIs |
| indexes | Reproducible database indexes |
| api | Advanced service entry points |

New persistent documents include Recurring Payment Agreement,
Recovery Payment Instruction, Recovery Lifecycle Request and
Recovery Financial Review.

Existing Customer Payment Commitment and Recovery Payment Allocation
documents are extended rather than replaced.

Financial services validate scope and capacity under account locks.
Current-read ledger queries reduce stale balance decisions.

Schedule fingerprints and installment keys protect configuration
integrity and duplicate generation.

Six financial lookup indexes are ensured during installation and
migration. Index setup is idempotent and validates column order.

The Advanced Recovery Center is a separate frontend consuming
scoped backend services. Shared frontend architecture and unified
navigation are implemented through the shared customer workspace.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Shared frontend architecture

The application now uses reusable frontend components:

- customer_selector.js: customer autocomplete, record search,
  keyboard interaction and debounced request management.
- workspace_panels.js: shared recovery and credit controllers
  used by standalone pages and the customer workspace.
- recovery_design.css: application-scoped visual standards.

Existing business services remain the authority for validation,
permissions, accounting boundaries and financial operations.

Page wrappers delegate to shared controllers rather than
duplicating complete implementations.

<!-- PHASE5_HARDENING -->
## Phase 5 services

`forecasting/` contains forecast calculation, reconciliation, targets, attribution, snapshots and controlled retention. `retention_audit.py` creates immutable evidence within the deletion savepoint; no customer payload duplication and no service-level commit. Scheduler commits snapshot transactions inside a site Redis lock. Assignment history uses a ContextVar identity guard. See [financial definitions and transaction policy](FORECASTING.md).

## Phase 6 communication architecture (released)

`communication.policy` is site-free text/contact/time/frequency/signature policy.
`documents` owns configuration validation and a per-document ContextVar for trusted
service writes. `access` constrains native reads/shares. `service` owns manual
consent/draft/compose/response/cancellation without commits. `escalation` derives
conditions and owns lifecycle/audit. `outbox` owns committed claim/finalization
boundaries, `adapters` the fixed provider interface, `webhook` signed raw-body replay
storage, and `automation` bounded per-site scheduler work. No transport runs inside
a DB retry. Unknown acceptance is never automatically resent. ERPNext accounting
is read-only to these modules. See [communication guide](COMMUNICATIONS.md).

## Phase 7 analytics implementation boundary

The `analytics` package adapts existing financial services and native source reads
into four Script Reports. `policy` validates dimensions/date windows/pages; `metrics`
contains site-free Decimal contracts; collection facts partition actual cash;
portfolio uses native receivable aging; operations expose current lifecycle facts;
forecast analytics compare targets and immutable observations. No analytics DocType,
ledger, scheduler, transport or shared result store is introduced. Native source
access and current recovery account scope remain required. A context-local account
identity memo applies only during read-only report execution and is discarded at
return/error; normal writes retain original uncached authorization behavior.
Recurring reconciliation accepts preloaded authorized installment rows for reports;
existing mutation paths continue to obtain locking database reads. See
[Analytics](ANALYTICS.md) and [development status](DEVELOPMENT_STATUS.md).

The analytics credit adapter verifies complete native visibility of bounded GL,
order, delivery, billing-invoice and approval sources before the installed ERPNext
exposure helper runs. It reuses temporary-facility resolution and hold semantics;
latest permanent/hold decisions are ordered by decided_on and name. It emits one
current position per recovery account and permits today only, without historical
policy reconstruction, writes or sales enforcement.

## Phase 8 configuration architecture

The registry is the union of the existing Single's configured company and native
`Recovery Company Settings` records for additional companies. The Single remains
its company's sole editable source, so upgrades copy no owner values. Duplicate
sources/default rebind are rejected under a current Single-identity lock. Native
additional-company identity is immutable; configuration is retained for history.
Native permissions combine management capability and Company read scope, with
legacy shares failing closed. Account/company/currency metadata is revalidated.

`configuration.context` carries identity in a ContextVar with nested/error cleanup;
`configuration.scope.authorized_company` adds native company authorization.
`registry.read_settings` is internal selection, not a permission bypass or public
payload. There is no cross-request registry/result cache. Transaction owners retain
full rollback/retry responsibility for MariaDB conflicts. Native configuration and
selector metadata, native read scopes, explicit API company routing and
analytics filters are tested. `recovery.get_settings(company=None)` resolves the
registry; it is internal selection rather than authorization. Business account
checks resolve context/default, while native lists may span permitted companies.
Additional-company sync stamps its own configuration metadata. Signed callbacks
select policy-company settings; outbox claims select account-company settings.
Read-only report/forecast API identity/share memos include user/company and reset on nested/error return;
no financial values are memoized. Company job dispatchers now own independent
transactions/locks and durable child bindings. Forecast Center has controller-local
company selection and stale request guards. Consolidated analytics reuses the existing
native sources with separate currency summaries. Customer360 binds embedded panels
to an immutable company/lifecycle capability. Operational centers remount controllers
on selection; old data/dialog actions and cleanup cannot affect the new context.
Native account identity is immutable with a composite unique constraint; migration
preflight rejects inconsistent history without repair. Final native/API/browser/
job and deployment gates pass. See MULTI_COMPANY.md for the complete audit.

## Phase 9 architecture released

`enforcement/` separates pure Decimal policy/exposure arithmetic, trusted current
source readers, native access/controllers, transaction lifecycle/status extensions,
scoped APIs, maker-checker document exceptions and audit ownership. Three new
models hold company policy, immutable sales decisions and service-owned exceptions.
Native before-submit locks Customer; after-submit observes final native links/GL.
The full-rollback rejection connection writes only recovery audit, never swaps or
commits the sales connection. Three recovery-only lookup indexes are migration hooks.
No scheduler or accounting/source mutation is introduced. See SALES_ENFORCEMENT.

## Durable aging health (Phase10 unreleased)

`credit/aging_health.py` and Recovery Aging Health separate current assessment
success from retained risk detection. Names hash the structured company/customer pair;
company-run records use a distinct explicit scope and no customer. Native Link
defaults are cleared for that scope. Internal writes require the configured named
automation actor and a document-bound capability. Readers prove company/customer
scope; internal company-run rows are not native report facts. Current summaries
join only already-authorized risk identities to health. Missing/review/failed or
previous-run health fails closed. No balances or exception bodies are duplicated.

`aging_sync` writes health and risk state in its caller's transaction. Credit stage
owners roll back failures, persist sanitized failure health separately, then may
continue independent alerts; those alerts exclude failed aging evidence. No service
surprise commits, new job, automatic policy or activation is introduced.

### Forecast chart lifetime

Forecast Center owns its native Chart instance and destroys it before replacing
content, changing company or hiding its cached Desk wrapper. Supported options
also disable entry/update animation: native SMIL temporarily swaps the SVG and
can race a mobile resize even while the chart is live. These are distinct cases;
listener cleanup alone does not protect the animation window. Server business-day
report defaults match backend date validation across browser timezone boundaries.
