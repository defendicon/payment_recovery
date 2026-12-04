# Reports and analytics — Phase 7 development

Phase 7 is under implementation and is **not released**. Native reports implemented in source are Recovery Collections, Recovery Operations,
Recovery Portfolio and Recovery Forecast Analytics. Their definitions and current
verification boundaries are described below. Remaining verification and release gates are listed in
[Development status](DEVELOPMENT_STATUS.md). New reports require migration; no
production report migration or feature activation has occurred in this phase.

## Financial and time definitions

Recovery Collections counts submitted, non-opening Customer Receive Payment
Entries for the configured company and receivable account (`paid_from`). The cash
measure is company-currency `base_received_amount`, with inclusive posting dates.
Cancelled payments, adjustments, journals, allocations and promise applications
are not extra receipts. A receipt is counted once. Payment-mode grouping uses the
native Mode of Payment; absent modes are Unspecified.

Historical officer grouping uses recorded assignment history within the currently
authorized customer portfolio. Unknown Historical Assignment, Ambiguous Assignment
and Unassigned remain distinct. Current assignment never substitutes for missing
historical evidence. A priority filter selects current account priority.

Purpose grouping requires separate native Recovery Payment Instruction read
permission. An active confirmation contributes only its confirmed amount to its
purpose; the remainder is Unconfirmed Purpose. Absent or revoked instructions
leave the entire receipt unconfirmed. Purpose groups partition the qualifying
cash total, but their distinct receipt counts are not additive. A purpose filter
returns only that confirmed part of each receipt. Overconfirmation, duplicate
identities or mismatched instruction/customer/account references fail closed.

Recovery Operations reports current lifecycle state. Due dates constrain commitment
selection, creation dates constrain messages/reviews and opening dates constrain
escalations. Persistent risk rows describe current assessments and include detection
freshness; the date filter does not reconstruct a past risk register. As Of is a
posting/schedule reference date, never a promise that past document state has been
reconstructed. Future due windows are supported only for schedule datasets, within
365 days of As Of. Other windows end by As Of. As Of cannot be in the future.

Commitment reports expose promised, received and remaining amounts and validate
`promised = received + remaining`. Received against a promise is an application
measure, not additional cash. Broken-promise percentage excludes Cancelled and
Superseded records; it counts Broken Promise and Partially Paid - Overdue. Current
fulfillment uses received/promised across that eligible set. Due State is evaluated
at As Of against promise date; current lifecycle status is displayed separately.
Recurring installment links and integrity-checked agreement performance are available as described below.

Message acknowledgment is an observed response measure. It does not prove that a
message caused payment. Delivery and acknowledgment remain separate facts. Report
columns omit message body, contact destination, consent and provider payloads.
Escalation SLA compares due time with actual resolution time for resolved cases
and execution time for open cases. Resolution duration is elapsed hours from
opening to resolution; incomplete cases have no invented duration.

Risk exposure, approved limit and utilization are per assessed condition. Overlapping
risk conditions are not summed into company exposure. Detection within 45 minutes
is labelled recent; that does not guarantee a new financial assessment. Financial
review reports show lifecycle/occurrence metadata and omit private review notes.

## Scope, pagination and exports

All four reports require an enabled recovery user, dashboard capability, native report
permission on Customer Recovery Account, company/customer scope and native read
permission on each source. Dedicated officers without native Payment Entry read
access cannot view collection cash facts. Nothing grants that permission implicitly.
Operational officer filters use current portfolio assignment; collection officer
filters use historical evidence. Guessed companies/customers and stale shares do
not provide access. Every run rechecks scope; no shared cache or prepared results
are introduced.

Reports return at most 200 rows per page (default 50), from a bounded source set:
1,000 accounts and 10,000 source/history facts. A larger source set fails with a
request to refine filters rather than returning partial totals. Date windows are
at most 366 inclusive days. Deep offsets beyond 10,000 are rejected. Summaries
cover the entire filtered source set; the displayed page can have smaller totals.
Unlike currencies are rejected. No exchange-rate conversion is performed.

Native synchronous CSV/XLSX export uses the report reference DocType's native
export permission, then executes the same scoped report. Existing recovery export
denials are retained; report availability does not grant export. Export covers the
selected page. No scheduled report, provider, email transport or background export
job is configured by this feature. Tests invoke only synchronous synthetic export.

## Developer interfaces and validation

GET `payment_recovery.analytics.collections.get_collections(filters)` accepts a
JSON object with company, from_date, to_date, as_of, customer, officer, priority,
status, purpose_code, payment_mode, group_by, page and page_size. Unsupported keys,
dates and dimensions are rejected. Groupings: customer, officer, day, purpose,
payment_mode. Status, when supplied, must be Submitted.

GET `payment_recovery.analytics.operations.get_operations(dataset, filters)` uses
the same validated filter contract, with dataset-specific status/grouping allowlists.
Implemented datasets: commitments, agreements, advances, allocations, credit_positions,
credit_holds, temporary_credit, credit_approvals, communications, escalations,
credit_risk and financial_reviews. Payment-mode filters are rejected here. Purpose
applies to commitments, agreements, allocations and advances.

Collection results include company, currency, as_of, period, time_basis, definition,
filtered total_amount, distinct receipt_count, total_rows, page/page_size and records.
Operational results include those context fields, officer_basis, dataset, summary
and records. Grouped rows contain dimension and dataset-specific metrics. Services
perform no writes or transaction commits. Validation or source overflow returns a
validation error; scope/native permission failure returns a permission error.

Fast checks use `python -m unittest discover -s payment_recovery/tests -q` and the
existing Node regression suite. `integration_analytics` refuses normal bench sites
and uses only the private synthetic sockets site. It checks real receipt submission
and cancellation, native report execution/export denial and authorized synchronous
CSV, scoped roles, purpose partitions, real communication/escalation lifecycle,
risk/review privacy, future promise selection, overflow and six complete accounting
table hashes. Browser/runtime, broader analytics and full release evidence remain
separate gates; consult the status file for actual results.

## Additional Phase 7 adapters under verification

Recovery Portfolio executes the native ERPNext Accounts Receivable report once for
current permitted customers, on the configured receivable account. Its due-date
aging uses the existing validated native buckets (before aging date, 0–30, 31–60,
61–90, 91–120, 121+). Positive voucher balances and negative credit are separate;
net outstanding equals positive receivables minus credit. Only positive positions
contribute to displayed aging buckets. Unknown due dates remain separately visible.
No balances are read from the account's last synchronized amount. As Of is the
ledger posting cutoff; portfolio membership, assignment, follow-up dates and promise
balances are current. From/To do not filter this current portfolio. Workload counts
next-follow-up dates before/on As Of or absent dates. Pipeline sums current positive
remaining promises, with Cancelled/Superseded excluded, and separately counts dates
before As Of. It is not an additional cash projection. GET interface:
`payment_recovery.analytics.portfolio.get_portfolio(filters)`.

Recovery Operations additionally supports agreements, allocations, advances,
credit_holds, temporary_credit and credit_approvals. Agreement start dates select
current schedules; integrity-checked generated installments supply principal,
unpaid, cancelled unpaid and received applications. Not-generated amount is planned
schedule value less generated principal, without pretending it has been promised
or received. Allocation history uses receipt posting dates; active applications
and reversals are separate, and neither increases collection cash. Native linked
receipt and promise reads remain mandatory.

Advance rows are confirmed instructions linked to recurring agreements; current
unused capacity uses the existing advance allocation validator. Native receipt,
agreement, allocation and promise source permissions remain required. Revoked
instructions have zero available capacity; disabled advance allocation likewise
returns zero, with a clear basis. No private confirmation/revocation reason is
returned. At most 100 account/agreement groups are validated per execution.

Credit decision reports select request creation windows and expose current decision
status and decision dates, without request/decision notes. Temporary validity is
Not Approved / Not Yet Valid / Within Approved Window / Expired at As Of. An approved
window does not imply it is the latest effective customer policy. Hold rows are
Hold/Release decision history, not an inferred current hold. Requested/recorded limits
and overlapping credit approvals are not summed. These distinctions are mandatory
when interpreting or exporting the report.

Recovery Forecast Analytics supports targets and forecast_accuracy. GET interface:
`payment_recovery.analytics.forecast.get_forecast_analytics(dataset, filters)`.
Targets use period overlap, prorate the original target by inclusive calendar days,
and compare qualifying receipts only in the selected overlap through As Of. Officer
targets use historical assignment evidence. Achievement is actual/target-to-date.
Customer and officer filters select those target scopes; priority is unsupported.
Snapshots select forecast generation dates; immutable original customer scope and
payload integrity are verified. Actual receipts use each forecast's original period
through As Of, and completion requires As Of strictly after period end. Original
capped values remain unknown when absent. Snapshot customer/officer/priority filters
are rejected. Grouping by horizon returns observation counts and mean completed
errors, never summed projections or actual cash. At most 200 snapshots are read.
Native source target/snapshot rights remain management-only as before; report
availability does not grant those rights or enable forecasting.

All four reports preserve native export permission on Customer Recovery Account.
Source cap overflow fails rather than yielding partial totals. The current scope
has no shared cache, external delivery or scheduled report configuration. These
additional adapters are under verification; release status is in DEVELOPMENT_STATUS.

Read-only report execution memoizes permitted account identities only within that
execution. Every native source/document permission check still runs. The memo is
discarded on success or exception, and is never enabled for normal mutation calls.
This is not a shared permission/result cache: subsequent executions re-read user
enablement and portfolio assignment. A measured 250-promise test returns a 50-row
page with the full 500 total using 633 SQL statements in about 0.3 seconds on the
private QA database, with a hard regression budget of 1,000 statements/five seconds.
This does not certify all datasets at their maximum caps.

## Current effective credit positions

Recovery Operations dataset `credit_positions` gives one current position per
permitted recovery account. It requires company-wide recovery capability and
native read permission for contributing sources. As Of must be today; date-window
filters do not reconstruct historical policy or limit the approved decision history.
The source set is capped at 100 accounts and 10,000 facts per source, including
bounded delivery and invoice child facts. Refine customer/priority filters on overflow.

Exposure reuses the installed ERPNext helper: uncancelled customer GL balance plus
unbilled Sales Orders and uninvoiced Delivery Note items without Sales Order/Invoice
references, using native base amounts. Billing links reduce delivery exposure.
Every contributing ledger voucher, order, delivery and linked billing invoice must
be natively readable. Hidden parent rows fail closed instead of understating totals.
Unsupported ledger vouchers and foreign-currency customers require review.

The latest approved permanent policy is combined only with a currently valid
temporary approval attached to that same permanent decision. Multiple active
facilities fail for management review. The latest approved Hold/Release determines
current hold state; review dates signal review rather than automatic release.
Excluded/disabled customers have no applicable approved limit. Missing limits and
utilization remain unknown. Available credit is zero for held/ineligible accounts;
otherwise it uses effective limit minus signed native exposure, floored at zero.
Credit balances can therefore increase availability under the existing policy.
These are monitoring figures; no ERPNext limit or sales enforcement is changed.

Rows expose exposure components, approved base/additional/effective limits,
utilization, available/excess credit, hold review and active temporary expiry.
Private approval reasons and provider/contact information are omitted. Grouped
summaries add known limits only and separately count unconfigured customers; limits
are separate customer facilities and must never be interpreted as a pooled facility.
