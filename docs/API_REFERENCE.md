# API reference

Use authenticated Frappe RPC `/api/method/<dotted.method>`. GET for read-only endpoints and POST for mutations where declared. These endpoints are not anonymous APIs. Native permission and application capability checks apply. Examples below describe the current implementation, not a versioned stability guarantee.

Operational financial calls can raise a validation error when native monetary
precision differs from the supported two-decimal contract or the configured
receivable uses another currency. Active sales facts use the same check; OFF
sales modes retain their bypass of app evaluation. This is a compatibility error,
not a retryable deadlock. The API does not rewrite accounting precision, amounts
or feature flags. See [financial boundaries](LIMITATIONS.md).

| Module prefix (`payment_recovery.`) | Methods |
|---|---|
| dashboard | get_dashboard; refresh_balances (POST) |
| followup | record_followup (POST) |
| credit.api | get_dashboard; get_customer_profile; get_credit_requests; submit_permanent_request, submit_temporary_request, submit_hold_request, decide_request (POST mutations) |
| credit.risk_api | get_risk_summary; get_risk_records; get_customer_risks; get_risk_details; get_top_exposure |
| credit.aging_reporting | get_aging_risk_summary |
| customer360.api | search_customers; get_overview; get_invoices; get_payments; get_orders; get_deliveries; get_commitments; get_followups; get_allocations; get_risks |
| customer360.aging | get_aging_summary; get_aging_records; get_unallocated_credits; get_aging_reconciliation (Administrator) |
| customer360.ledger_api | get_statement (GET) |
| customer360.ledger_export | export_statement (GET) |

## Parameter reference
- `record_followup(recovery_account, contact_method, outcome, next_followup_date, remarks, promised_amount=0, promised_date=None)`.
- `search_customers(search="", page=1, page_size=25, include_disabled=0)`; `get_overview(customer)`; section lists take `customer, page=1, page_size=25`. Invoices additionally support `outstanding_only=0`.
- `get_risk_records(status="Open", severity=None, customer=None, risk_code=None, search=None, page=1, page_size=25)`; `get_customer_risks(customer,status="All",page=1,page_size=25)`; `get_risk_details(name)`; `get_top_exposure(limit=10)`.
- Aging uses customer, report_date, basis (Due Date/Posting Date), payment_terms (0/1); record lists support pagination and view filters. Consult the installed function signatures for exact optional arguments.
- `get_statement(customer, from_date=None, to_date=None, voucher_type="All", opening_filter="All", search="", page=1, page_size=25, expected_fingerprint=None)`. Dates are ISO YYYY-MM-DD. Voucher filters: All, Sales Invoice, Payment Entry, Journal Entry. Entry filters: All, Opening Entries, Regular Entries. Maximum search length 140, page size 100. Response includes summary, filtered_summary, records, pagination, statement_fingerprint and permission_coverage_verified. `STATEMENT_CHANGED` requires reload.
- `export_statement(customer, from_date, to_date, expected_fingerprint, export_format="pdf")`: pdf, xlsx or print; binary response. Exports full period. Fingerprint required.

Credit request mutation signatures and assignment/WhatsApp endpoints should be checked against installed source before external integrations. Do not expose internal sync or reconciliation helpers as public endpoints. Use standard Frappe error handling; rejected input or permissions do not imply a zero balance.

<!-- PHASE4_V2_DOCUMENTATION -->
## Phase 4 V2 advanced service API

Advanced endpoints are grouped under payment_recovery.commitments.

Use authenticated requests with appropriate account and role access.
Do not call internal persistence helpers directly from integrations.

Principal service operations include:

| Module | Operations |
| --- | --- |
| service | preview_commitment, create_commitment |
| agreements | preview_agreement, create_agreement, transition_agreement |
| generation | preview_generation, generate_installments |
| allocation | preview_allocation, allocate_payment, reverse_allocation, reconcile_payment |
| instructions | confirm_payment, apply_instruction, revoke_instruction |
| lifecycle | preview_request, create_request, review_request |
| center | get_context, get_summary, list_register, get_details |
| review | scan, acknowledge |

The public API module may expose wrappers around these services.
Inspect the installed revision for exact whitelisted method paths
and signatures before integrating external clients.

Agreement creation uses a configuration and expected fingerprint.
Lifecycle review uses request identity, decision, reason and
expected fingerprint.

Payment allocation accepts a payment identifier, explicit commitment
and amount rows, a reason and a request identifier.

Register queries support scoped customer filtering, search and
pagination.

Mutation methods require authenticated authorization and use
server-side financial validation. Do not rely on client-side
feature checks for security.

Request and response schemas should be checked against the installed
revision; this development milestone does not promise a frozen API.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Customer search enhancement

payment_recovery.customer360.api.search_customers retains its
existing search, page, page_size and include_disabled parameters.

Search includes customer identifiers and eligible readable contact
fields. Frappe field-permission checks and customer-level access
checks remain part of the search path.

The API retains its paginated response contract. Database candidate
filtering reduces unnecessary matching work, but complete bounded
database pagination is not yet implemented.

Frappe v16 get_permitted_fields is imported from frappe.model.

## Phase 5 forecasting API

All paths below start with `payment_recovery.forecasting.` and require an authenticated enabled user. Scope and native permissions apply. Errors use Frappe validation/permission exceptions; no endpoint modifies ERP accounting.

| Method suffix | HTTP | Arguments | Result / permission |
|---|---|---|---|
| `api.get_forecast_configuration` | GET | none | currency, flags, horizon, can_manage; recovery dashboard access |
| `api.get_forecast` | GET | days (1–90), customer optional | status, dates, summary, daily, forecast, overdue, behavioral, recovery_plan, reconciliation; scoped dashboard |
| `api.preview_forecast` | GET | days optional | read-only management forecast without activating settings |
| `api.get_customer_forecast_panel` | GET | customer required, days optional | READY/PREVIEW/DISABLED, selected-customer summary/plan/reconciliation/target_achievement; customer authorization precedes disclosure |
| `targets.get_performance` | GET | from_date, to_date | scoped actual totals, officers, targets and attribution; management and enabled targets |
| `snapshots.save_forecast_snapshot` | POST | days optional | CREATED or ALREADY_EXISTS, snapshot, projected_amount; enabled snapshots/full-company management |
| `snapshots.list_forecast_snapshots` | GET | none | up to 100 history rows or DISABLED; full-company management |
| `snapshots.evaluate_snapshot` | GET | name | actual, gross/capped projection, completion, signed/absolute errors, realization; immutable integrity verified |
| `retention.get_retention_preview` | GET | none | PREVIEW, dependency state, days, cutoff, eligible_in_batch, deleted=0; full-company management |

Synthetic request: `GET /api/method/payment_recovery.forecasting.api.get_customer_forecast_panel?customer=Synthetic-Customer&days=30`. A manager preview may return `status: PREVIEW`; this never changes feature flags. A restricted customer raises PermissionError, including guessed identifiers. No baseline writer, destructive retention or scheduler service is whitelisted. Same-period snapshot requests return existing immutable history even if configuration changes. See [metric definitions](FORECASTING.md).

Forecast write transaction conflicts: MariaDB snapshot isolation may reject a
locking read with error 1020, surfaced by Frappe as `QueryDeadlockError` (or
`QueryTimeoutError` for lock timeout). Clients must restart the entire failed
request after framework rollback, rebuilding documents/settings. Never retry a
single query or continue the old transaction. Forecast Center retries its
idempotent snapshot-save request at most twice for these explicit exception
types; it does not replay unknown network failures or permission errors. Native
target clients must likewise retry a confirmed transaction conflict and retain
normal overlap/modified-document validation. Core services never add commits.

## Phase 6 communication API (released)

All paths below begin `payment_recovery.communication.`. Mutations are POST-only,
except signed provider `webhook.receive` which is guest POST with HMAC rather than
user credentials. Native scope and enabled-user/capability checks apply elsewhere.

| Path | Arguments / result |
|---|---|
| service.approve_template | template; APPROVED, version |
| service.record_contact | recovery_account, channel, contact_field, consented, opted_out, reason; RECORDED, masked_destination |
| service.preview_manual | recovery_account, template, optional commitment; PREVIEW, plain body/channel/version |
| service.create_manual_draft | same plus stable request_id; DRAFT or ALREADY_EXISTS, message |
| service.initiate_manual | message; INITIATED, compose_url, delivery_verified=false; or SUPPRESSED, reason |
| service.acknowledge_manual | message, reason; ACKNOWLEDGED or ALREADY_ACKNOWLEDGED |
| service.queue_manual | message; QUEUED or ALREADY_QUEUED; rejects disabled/unconfigured delivery |
| service.cancel_message | message, reason; CANCELLED or ALREADY_CANCELLED; only unclaimed states |
| service.get_message_actions | message; current manual/queue/cancel/acknowledge permissions |
| escalation.preview_escalation | recovery_account, rule; PREVIEW candidates or DISABLED |
| escalation.open_escalation | recovery_account, rule, reference, reason; OPEN or ALREADY_EXISTS |
| escalation.get_escalation_actions | escalation; current permitted lifecycle action list |
| escalation.review_escalation | escalation, action=Acknowledge/Resolve/Reopen, reason; current status |
| center.get_center | optional customer/status/channel/start; READY bounded rows or DISABLED |
| center.search_customers | search, page, page_size; scoped records, has_next |
| webhook.receive | URL configuration ID, signed raw JSON/headers; RECORDED or DUPLICATE |

See [communication protocol](COMMUNICATIONS.md) for callback format, state semantics,
limits, activation and provider limitations. Request owners must restart the full
transaction after explicit QueryDeadlockError/QueryTimeoutError; do not blindly
replay mutations after unknown network failure. A stable draft request_id prevents
duplicate drafts; it never establishes that delivery occurred.

## Phase 7 analytics

GET services, with a JSON `filters` object and no commits:

- `payment_recovery.analytics.collections.get_collections(filters)`
- `payment_recovery.analytics.operations.get_operations(dataset, filters)`
- `payment_recovery.analytics.portfolio.get_portfolio(filters)`
- `payment_recovery.analytics.forecast.get_forecast_analytics(dataset, filters)`

Operations datasets: commitments, agreements, allocations, advances, credit_positions, credit_holds,
temporary_credit, credit_approvals, credit_risk, financial_reviews, communications,
escalations. Forecast datasets: targets, forecast_accuracy. For example, a fictional
collection request can use `{"customer":"Example Customer","from_date":"2026-11-01",
"to_date":"2026-11-30","as_of":"2026-11-30","group_by":"day","page_size":50}`.
Dates cannot exceed the documented schedule/cutoff bounds. Unsupported filters
fail validation; unauthorized source/company/customer access fails permission checks.
Results carry context, records and filtered totals/observation summaries independent
of the selected page. Target/snapshot observations never have additive cash totals.
Native report execution and synchronous export retain native report/export rights.
See [Analytics](ANALYTICS.md) for exact metrics, dimensions, source caps and errors.

Current `credit_positions` requires today as As Of, company-wide recovery capability
and complete native financial/approval source visibility. It returns current approved
base/temporary limits, signed exposure components, hold review, utilization and
availability. Sources are capped at 100 accounts; missing approved limits stay null.

## Phase 8 selector metadata

GET `payment_recovery.configuration.api.get_companies` has no arguments. Requires
an authenticated, enabled user with `view_dashboard`; returns only registered
companies for which native Company read permission is granted without shares.
Response `message` contains `default_company` (null when unauthorized or outside
an active execution scope) and `companies`, an array of `{company, currency,
is_default}`. Boolean `can_initialize_default` is true only when no default exists
and the actor has management and native Single write rights; it supports initial
configuration without revealing an unauthorized default identity. It returns no
financial totals or settings values. PKR/USD records
remain separate; there is no exchange-rate/consolidation policy. Guest, disabled
and users without capability are denied. Metadata is refreshed per request.

Example: `{"default_company": null, "companies": [{"company": "Example Company B",
"currency": "USD", "is_default": false}]}`. Native `/api/resource/Recovery Company
Settings` requires settings management capability, standard DocType permissions
and Company scope; new and legacy shares are denied. No export/delete/share rights
are granted by this model.

Development forecast endpoints now accept optional `company`: `get_forecast`,
`get_forecast_configuration`, `preview_forecast`, `get_customer_forecast_panel`
(in forecasting.api), `save_forecast_snapshot`, `list_forecast_snapshots`,
`evaluate_snapshot` (in forecasting.snapshots), `get_performance` (in
forecasting.targets) and `get_retention_preview` (in forecasting.retention).
Existing arguments/method restrictions remain. Omission resolves active context,
then the legacy default; an unauthorized default is denied, never replaced by
another permitted company. Explicit unconfigured/unauthorized companies and nested
scope conflicts fail closed. Snapshot name/company mismatches remain denied.
Analytics `filters.company` selects an authorized exact company for all four reports.
Currencies remain separate. The other78 whitelisted recovery, credit, Customer360,
commitment/allocation/recurrence and communication endpoints now also accept optional
`company` and enter authorized execution scope, while retaining their existing
method restrictions and finer capability/reference checks. Internal nested calls
inherit the active scope. Signed webhook authentication remains bound to the URL
configuration and its own policy company instead of an interactive company argument.
Company jobs and Forecast Center selection have initial private verification;
company-aware Desk/embedded selectors now have private browser verification;
Phase 8 final isolated and selected production release gates pass, with detailed
evidence in DEVELOPMENT_STATUS. This remains bounded verification of documented paths.

Native default `Payment Recovery Settings` access additionally requires native scope
to the persisted default company; an additional-only settings administrator cannot
read it. Saves require scope to both existing and proposed company, preventing a
forged rebind. Use `Recovery Company Settings` for an additional company.

### Consolidated company analytics — released

GET `payment_recovery.analytics.consolidated.get_consolidated(filters=None)` accepts
a JSON object: `dataset` collections/portfolio/commitments; `companies` an optional
distinct list (maximum20); and source date/customer/officer/priority/status filters.
An empty native MultiSelectList selects all permitted companies within the cap.
Every explicit identity is authorized before facts are read; denied identities fail
the whole request. Requires view_company_customers and native recovery report/source
rights. `records` contains company/currency/availability and full filtered summaries;
`currency_totals` contains separate currency dictionaries. There is no grand total
or conversion. Disabled-company rows contain no financial fields. Promise amounts
remain management history, never additional cash. The standard native Report uses
the same runner and retains native export permissions; prepared reports/total rows
are disabled. Company/date validation applies even to empty/disabled selections.

## Phase 9 sales enforcement (released)

All paths below use prefix `payment_recovery.enforcement.` and an enabled
session/native company/customer/source permission. No production activation.

| Method | Path | Arguments | Result |
|---|---|---|---|
| GET | `api.get_document_state` | `sales_doctype`, `sales_document` | Mode, currency, can_request, own request statuses; no financial totals |
| GET | `api.monitor_document` | Same source identity | Management/audit facts/decision from the same authorized request snapshot, or DISABLED; not a simulated submission |
| POST | `exceptions.request_exception` | Source identity, maximum_exposure, valid_until, reason | Pending exception identity; saved draft and native write required |
| POST | `exceptions.review_exception` | exception, Approved/Rejected decision, reason | Decision; separate authorized approver, unchanged current draft/policy, expiry |

Native sales submit/update hooks enforce the company policy with OFF defaults;
there is no public bypass argument. Exceptions are consumed transactionally only
on submission, never inherited by amendment, and cannot suppress native credit
validation. Owner code must roll back the entire failed sales transaction and
rebuild on deadlock/timeout. Do not replay unknown network outcomes. See
[Sales Enforcement](SALES_ENFORCEMENT.md) for definitions and verification boundaries.

Phase9 additionally exposes GET `payment_recovery.enforcement.reporting.get_history`
with JSON filters company/customer/sales_doctype/sales_document/outcome/from_date/
to_date/page/page_size. It requires full-company audit capability and current native
source authorization, bounds31calendar days/2000facts/page size1–100, and returns
company,total_rows,page,page_size,records,accounting_writes=0. No money grand total.
Native `Recovery Sales Decisions` reuses it and native export rights. Unknown
approved limits remain null with `has_approved_limit=0` in immutable source evidence.


### Phase10 aging summary semantics (unreleased)

Existing aging risk summary/dashboard responses retain their scope checks.
`open_conditions` and monetary KPI sums now describe verified recent observations;
`stored_open_conditions` retains all open aging evidence, `stale_conditions` records
expired observations, and `unverified_conditions` records missing/failed/review/
superseded assessment health. These excluded counts can overlap. `amount_scope`
identifies the measured subset. An excluded customer's amount is unavailable,
not proven zero. Native register evidence and detection timestamps remain unchanged.
Recovery Aging Health has no public mutation RPC, sharing/import/export or client
activation switch. The normal named scheduler actor writes its operational state.


Legacy credit/Customer360 `sales_blocking_enabled=false` describes the monitoring
operation and is not a company-policy availability signal. `enforcement_scope`
explicitly identifies that boundary. Actual document modes come from the scoped
sales document-state API; a company can have different modes for different sales
stages. Workspace monitoring text never asserts that configured sales policy is OFF.
