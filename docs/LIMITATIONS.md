# Current limitations and verification boundaries

Phases 1–9 are released on the reference Frappe 16.53.0 / ERPNext 16.52.1 /
Python 3.14 / MariaDB environment. Phase 10 final release verification is in
progress. Release makes a feature available; production activation remains an
owner decision. [Development status](DEVELOPMENT_STATUS.md) records actual gates.

## Financial and workflow boundaries

- ERPNext remains the ledger. Recovery allocations, credit approvals, forecasts
  and communications do not post or rewrite accounting transactions.
- Supported qualifying cash receipts are submitted, non-opening customer Receive
  Payment Entries in the configured company/receivable account and company
  currency. Journals, credits and allocations are separate measures, not cash.
- Purpose matching, recurring agreements and controlled lifecycle changes are
  configurable. Legacy matching and advanced matching must not run together.
  One confirmed instruction is supported per Payment Entry. Unsupported currency,
  deduction or reference conditions require financial review.
- Reconciliation is scheduled or explicitly requested. Disabling it can leave
  recovery statuses and cancellation reversals pending; an accounting cancellation
  alone does not guarantee an immediate recovery-layer reversal.
- Acknowledging a financial review does not resolve its accounting cause.
- Current accounting records and Payment Schedule data drive historical reports;
  these are not immutable reconstructions of past portfolio/lifecycle membership.
  Statement fingerprints are request-time consistency checks, not saved snapshots.

Core money decisions use a two-decimal contract with explicit half-up rounding
for derived recovery amounts; native submitted ERP amounts remain authoritative.
Operational registry reads and active sales facts reject effective native Currency
precision other than two, incompatible custom amount-field precision, and a
receivable account outside company currency. Native configuration/history remain
available for review. No accounting setting or amount is changed by the check.
Zero- and three-decimal monetary policies require a separately implemented and
verified compatibility extension; do not change native settings to bypass the
guard. FX rates, quantities and percentages retain their separate precision.

## Sources, scope and scale

- Multi-company configuration, selectors, jobs and native/API/report isolation
  passed Phase 8 gates. Company-currency summaries remain separate. No FX
  conversion or mixed-currency grand total is implemented.
- Ledger supports Sales Invoice, Payment Entry and matching customer Journal Entry
  vouchers in company currency. Native source/field access must be complete.
  Limits are 20,000 statement rows and 10,000 export rows. Large ledger performance,
  every complex journal and all PDF/print environments remain unverified.
- Independent aging verification supports defined company-currency invoice/payment
  cases. Unsupported journals/FX or incomplete coverage must not resolve existing
  risks. Accounting mismatch persistence remains limited by eligibility guards.
- Phase 10 excludes stale detections from current aging KPI amounts while retaining
  stored evidence and stale counts. Durable customer/company assessment health
  now suppresses missing/failed/superseded observations in KPIs and alerts;
  native, HTTP, browser and dedicated RQ verification passes; final release remains
  open. Legacy APPLY now delegates to the guarded
  named-actor coverage path; legacy preview remains available.
- Analytics uses explicit source/date/page limits. Current credit positions cap
  at 100 accounts. The 250-promise query/time gate is measured; maximum supported
  volume and arbitrary customer-search scale are not performance certifications.
- Sales policies default OFF. Foreign-currency standalone delivery/billing ratios,
  source overflow and unavailable audit storage require review. Native audit lists
  cap at 1,000 candidates; filtered history is at most 31 days / 2,000 fully
  authorized facts. Refine filters. Import-row/workflow/bulk tests do not prove
  every committing import batch, custom controller or third-party workflow.

## Communications, security and operations

- No live WhatsApp/SMS/email adapter is installed. Only an isolated, network-free
  mock is verified. Real delivery requires a reviewed idempotent adapter, approved
  credentials and separate activation. Opening a compose link is not delivery.
- Communication selection caps 20 active rules per kind/company; promise/risk
  sources cap 2,000 per account/customer. Overflow fails explicitly.
- Audit evidence deletion/purge is not implemented. Forecast snapshot retention is
  separately enabled, bounded and transactionally audited; it does not purge audits.
- Native/API/list/share/export checks, named-user browsers, real independent races,
  dedicated RQ, fresh installation and repeated supported migrations have recorded
  evidence. These do not certify every prior-phase workflow, theme/device, old
  legacy-version database or other database engine. Framework administrators/raw
  SQL remain privileged trust boundaries.
- The Phase 10 dependency scan reports advisory findings in bench-managed Python
  packages; [applicability and isolated candidate evidence](DEPENDENCY_REVIEW.md)
  are recorded, and supported remediation remains a release gate. A clean `pip
  check` verifies dependency consistency, not absence of vulnerabilities. No
  framework version or installed production package is changed by the app review.
- PDF uses a generic company header. Custom letterhead and consolidated statements
  remain enhancements. Public pattern scans are not a complete security audit.

## Final release gates still open

Phase 10 must finish supported dependency remediation, the latest precision
regression gate, complete exact-source regression/migration and deployment checks,
manual/activation review, confidentiality review, version/tag/artifact conventions
and source synchronization. No stable final release or 100% completion is claimed.
