# User guide

Open the Payment Recovery workspace from Desk. Available pages depend on role and document permissions.

## Daily workflow
1. Open the Recovery Command Center and review due or missed follow-ups, balances and priorities.
2. Open a recovery account and inspect the customer history. Assign an eligible officer through Recovery Assignment Manager if authorized.
3. Record contact method, outcome, remarks and next follow-up date. For a promise to pay, enter amount and promised date. Only one active commitment is supported per recovery account.
4. Use manual WhatsApp reminders where available; review the message before sending. In-app reminders and ToDo tasks are configurable.
5. Open Credit Management Center to review exposure, policy status and open risks. Submit or decide requests only within assigned authority.
6. Open Customer 360 to review invoices, payments, orders, deliveries, commitments, follow-ups, allocations, risks, aging and General Ledger.
7. Review aging credits and accounting exceptions separately from collectible overdue amounts. Export a complete ledger statement when needed.

Do not interpret a recovery promise as an accounting receipt. Check the actual ERPNext Payment Entry and GL. Automatic matching remains disabled in the validated deployment; recorded commitment status may therefore be stale. Escalate discrepancies to an authorized accountant.

<!-- PHASE4_V2_DOCUMENTATION -->
## Advanced recovery workflow

Open Advanced Recovery Center from the Payment Recovery workspace.

Select a customer recovery account to inspect customer-specific
commitments, recurring agreements, instructions, allocations,
approvals and financial reviews.

For a single payment promise, create an advanced commitment with an
amount, due date, title and purpose.

For recurring arrangements, preview a schedule and submit an
agreement for independent approval. Activate approved agreements
and generate due installments.

Confirm the business purpose of incoming payments before applying
general recovery or special-settlement instructions. Invoice matching
must respect submitted accounting references.

Use allocation history to inspect received amounts and reversals.

Use lifecycle requests to revise or cancel commitments and agreements.
A different authorized reviewer must approve controlled changes.

Financial reviews identify issues requiring operator attention.
Acknowledging a review does not itself correct accounting records.

Monitoring mode permits inspection while advanced financial features
remain disabled.

See ADVANCED_COMMITMENTS, RECURRING_AGREEMENTS, PAYMENT_ALLOCATION
and LIFECYCLE_MANAGEMENT for detailed workflows.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Unified daily workflow

Open Payment Recovery > Customers > Customers.

Search and select a customer using the autocomplete. The profile
opens directly without a separate search or profile button.

Use Overview, Accounts, Recovery, Credit, Risk and History to
access the relevant customer workflows. Existing standalone
management pages remain available for cross-customer operations.

Actions depend on the user's permissions and enabled features.
See [UI/UX Guide](UI_UX_GUIDE.md).

<!-- PHASE5_HARDENING -->
## Forecast Center and customer forecasts

Use Forecast for gross/capped projections and Recovery Plan for action priorities. Management preview is read-only when forecasting is disabled. Targets, Performance and History provide scoped management workflows; Save Forecast stores immutable history and Preview Retention does not delete. Review excess promises without silently changing commitments. See the [forecast workflow](FORECASTING.md).

## Phase 6 communication workflow (released)

Communications is available from the sidebar/workspace, Recovery Center, Customer
360 Recovery Actions and native recovery account/commitment forms. Select a scoped
customer, record explicit native-contact consent/opt-out evidence, preview an
independently approved template and save a draft. Preparing/opening a compose link
records initiation without claiming delivery. Record customer acknowledgment with
a reason. Cancel only unclaimed messages. Provider queue controls require an
explicitly enabled approved provider; no live provider is currently installed.

Scoped supervisors/managers review open escalations and SLA due times, acknowledge,
resolve or reopen with a reason. Internal reminders are generic ToDos; the recovery
record retains financial details and current permissions. Auditors have read-only
access. Status/channel filters and customer selection limit dashboard rows. Read
[communication guide](COMMUNICATIONS.md) before configuring automation.

## Reports and analytics (Phase 7)

Workspace shortcuts open Recovery Portfolio, Recovery Collections, Recovery
Operations and Recovery Forecast Analytics after migration. Select the company and
customer scope you are permitted to read, set the relevant dates/dataset, then
refresh. A page shows at most 200 rows; summaries describe the entire filtered
source set. Refine filters if a source cap is exceeded. An empty page can coexist
with nonzero filtered totals. Source permission failures require review by the
site administrator; report access does not grant financial permissions.

Use Portfolio for current workload and native aging at a posting cutoff, Collections
for actual qualifying receipt cash, Operations for promises/applications/lifecycle
history, and Forecast Analytics for target comparison and immutable observations.
Promise applications, advances, reversal history and overlapping forecasts must not
be added to actual cash collections. Past As Of does not reconstruct past portfolio
membership or current lifecycle states. Export remains available only with native
export rights and contains the selected page. Read [Analytics](ANALYTICS.md) before
interpreting totals and the documented compatibility/performance boundaries.

In Operations, choose `credit_positions` for today's effective approved limits,
exposure, utilization and active hold/temporary expiry. Choose the separate
credit decision datasets to review request history. A hold review date requests
review and never releases the hold automatically. Blank limit/utilization values
mean no applicable approved facility. Filter by customer if the 100-account current
credit cap is exceeded. Customer limits are separate facilities, not pooled credit.

## Multi-company configuration — in development

The default company continues to use Payment Recovery Settings. Additional companies
have a native Recovery Company Settings form for authorized settings administrators.
Choose the company and its leaf Receivable account; currency follows Company. Saved
company identity is fixed. All new activation flags start OFF. Native account choices
are filtered by company; the server also verifies binding and currency. Settings
records are retained for history; disable automation instead of deleting them.

This form/metadata foundation is verified privately. Operational company selectors,
financial views and per-company jobs now have isolated QA evidence; Phase 8 is not
released. Keep using the existing single-company workflow until the release gate.

Development APIs accept an optional authorized company; reports use their Company
filter. Omitted company retains the current/default company and an unauthorized
default is denied. A shared ERPNext customer has distinct recovery accounts per
company. Currency results stay separate. In development, Forecast Center offers a
permitted company selector and opens that company's settings form. Other Desk views
are still being integrated; no activation is implied by configuration.

A manager permitted only an additional company uses Recovery Company Settings.
The default Single is restricted to managers permitted its default company; changing
its company also requires native permission to the proposed company.

In the unreleased development build, Recovery Consolidated Analytics compares
collections, current portfolio or promises across up to20 permitted companies.
Select companies and dates, then read each company's currency and availability.
Summary cards remain separate by currency. Blank disabled-company amounts are
unavailable, not measured zeros. Promise amounts are not cash. Report exports
require native export permission. Other Desk pages still need company integration;
continue to treat Phase8 as unavailable in production until its release gate.

The development Settings sidebar opens Recovery Configuration. With one permitted
company it opens that company's authoritative form directly. With several, choose
a company and Open Company Settings; the additional configurations list remains
available. A company selector does not activate automation.

Phase8 company selectors (released): choose a permitted company in Customer360,
Recovery, Credit, Advanced Recovery, Assignment or Communication Center before
loading data. Customer360 retains that company through ledger/aging/export and
embedded actions. Switching companies clears the previous profile and pending
dialogs; select the customer again. Returning to a cached page rechecks permission
before showing figures. Center navigation carries the selected company. Recovery
Center Settings opens the default Single or the selected additional-company form.
On a new install, Recovery Configuration offers Configure Default Recovery Company
to an authorized settings manager; choose a native permitted company/receivable
account through the Single. No operational feature is activated by this navigation.

## Phase 9 sales workflow under verification

New company sales policies default OFF. In an authorized isolated deployment, save
a draft Sales Order/Delivery Note/Sales Invoice and use Recovery → Request Recovery
Exception. Specify maximum total company exposure, expiry within30days and a
justification. A different authorized recovery credit approver reviews the native
exception form. Approval is for one unchanged document/policy and one submission;
it cannot override ERPNext's native validation. Current-position monitoring does
not add a draft or simulate submission. Production activation remains separate.
