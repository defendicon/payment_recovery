# Communication and escalation — Phase 6 released

Phase 6 implementation `f06cae7` is released after isolated workflow/concurrency/
HTTP/RQ/browser/fresh-install/upgrade checks and supported verified production
backup, selected-site migration, build, graceful reload and read-only checks.
No production communication policy was created and no feature was activated.
No live external provider is installed or verified; mock acceptance never proves
customer delivery.

## Configure and use

A scoped Recovery Administrator creates a Recovery Communication Policy for the
configured company. The policy and each automation flag default OFF:

| Setting | Effect |
|---|---|
| Enabled | Allows recovery communication workflows |
| Enable External Delivery | Allows explicit queued provider delivery |
| Enable Internal Tasks | Allows generic internal ToDos |
| Enable Event Automation | Allows configured customer/internal event rules |
| Enable Escalation | Allows independent escalation workflow and rule selection |

External activation is rejected unless an approved provider is configured.
Set a valid IANA timezone, optional paired quiet-hour boundaries (HH:MM), daily
limit (1–100), cooldown minutes (0–525600) and maximum attempts (1–10).
Quiet intervals include their start and exclude their end; equal start/end means
all-day quiet. Overnight intervals and daylight saving use the configured zone.
Frequency is per recovery account/channel and counts initiated/claimed contacts
conservatively, including uncertain acceptance. The scheduler uses local dates
for event identity and system timezone for stored timestamps.

Templates declare company, event, channel and English/Urdu/Roman Urdu language.
Only these plain placeholders are allowed: customer_name, company, currency,
outstanding, agreed_payment, due_date, promise_status, officer_name and
next_followup_date. Attributes, indexing, conversions and format specifications
are rejected. Content is plain text; consumers must escape it in HTML.
A different authorized reviewer must approve the content. Editing content/scope
invalidates approval; the latest content editor cannot approve their own edit.

Use Communications in the sidebar/workspace, Recovery Center, Customer 360
Recovery Actions or native recovery account/commitment form. Select a customer,
record explicit consent or opt-out with evidence, select an approved manual
template, inspect its preview and save the draft. Commitment form navigation
carries the promise reference and server-validates its relationship. Search,
message status/channel filters, pagination and open escalation/SLA rows use
current native scope. Auditors can read without mutation controls.

Consent refers to an authorized native Customer contact field, with explicit
international E.164 phone format or a single valid email address. No country code
is guessed. For primary contacts the service checks the actual linked Contact,
including native read/field permissions and unsubscribe state, rather than a
potentially stale Customer cache. Destinations are encrypted in Frappe Password
storage. Message/audit rows hold masks and hashes, not plaintext destinations.
The dedicated Master Reader gets Contact read/select only. Every linked party
must be in current recovery scope; mixed/outside/no-customer contacts are denied.
Legacy Contact shares fail closed for these readers until reviewed separately.

Manual compose progresses Draft → Initiated → Acknowledged. Opening a
WhatsApp/email/SMS compose link never establishes Sent or Delivered. Reopening
an initiated link does not create another initiation audit. Recording a customer
response requires a reason. Initiation rechecks contact, consent, opt-out,
approved template, live eligibility, quiet hours and frequency under an account
lock. Preview writes nothing. Unclaimed Draft/Initiated/Queued messages can be
cancelled with a reason; a claimed send cannot be recalled by this application.

## Provider outbox and callbacks

Only Disabled and a network-free Mock provider are available. Mock is restricted
to `.invalid` synthetic sites. Provider configuration is a fixed allowlist, with
no arbitrary URL/dotted-path transport injection. Live WhatsApp/SMS/email requires
a reviewed adapter and approved credentials; this is an explicit activation
limitation, not a request to use personal sessions or real sends during QA.
`communication.adapters.Provider` defines send(key, channel, destination, body)
and an acceptance reference. Live adapters must honor durable idempotency keys,
distinguish explicit rejection from uncertain acceptance and avoid logging secrets,
contact details, message content or arbitrary provider exception text.

An authorized manual queue request or an event rule creates Queued work. Dispatch
revalidates source, recipient/template and current flags. Mutation paths use
current policy row locks and scoped financial/event reads rather than stale
repeatable-read snapshots. A transaction-owned job
commits Sending before transport. Explicit rejection records Failed and exponential
backoff starting at five minutes, capped at one day and configured attempt limits.
Exhausted failures stay visible for review. Unknown acceptance, unexpected adapter
failure or a claim abandoned for 15 minutes becomes Unknown without automatic
resend. Provider acceptance is Sent; only authenticated provider evidence advances
delivery. Internal ToDos are persisted in the same transaction as Sent and contain
a generic instruction, leaving financial details behind current recovery access.
No assignment notification/email helper is invoked.

POST `payment_recovery.communication.webhook.receive?configuration=<policy-id>`
uses headers X-Recovery-Timestamp, X-Recovery-Nonce, X-Recovery-Signature. Signature
is lowercase hex HMAC-SHA256 over exact bytes `timestamp.nonce.raw_body` using the
encrypted policy webhook secret (at least 32 characters). Maximum body is 64 KiB,
maximum skew/age 300 seconds, nonce length 16–128 alphanumeric/underscore/hyphen.
JSON must contain exactly message, event_key, provider_reference and status.
Allowed statuses: Sent, Delivered, Failed, Acknowledged. Scope/reference/state
checks reject drafts, manual initiation and wrong provider references. Callback
receipt may precede finalization; older status callbacks cannot regress delivery.
A unique policy/nonce hash plus body hash is stored transactionally in an immutable
Recovery Webhook Receipt. Same-nonce same-body repeats return DUPLICATE. No raw
body, destination, signature or secret is stored in the receipt. The endpoint
currently accepts only the isolated Mock configuration; no live callback is
represented as tested. Normal CSRF handling remains in place.

## Source events and escalation

Recovery Communication Rules specify an approved matching event template,
thresholds and an internal recipient where applicable. Supported source events:
upcoming/due/broken promises, overdue follow-ups, recurring installments due/missed,
risk severity, inactivity and high priority. Thresholds include age, live outstanding,
missed promise count, inaction, upcoming interval, priority and risk. Source facts
are re-derived from authorized records; client-supplied balances/risk are not used.
Dispatch rechecks the event. Event identity includes company/account/event/reference,
local date/channel/template content version; equivalent templates/rules do not
create duplicate same-day contact for the same event. Frequency limits apply
across templates and rules. Financial templates/records never change the ledger.

Internal escalation is independent of customer delivery and consent. Escalation
rules specify a scoped supervisor/manager recipient, SLA and reminder interval.
Use Open Escalation for a selected customer to preview eligible source references
and open one with a reason. Open records deduplicate per account/rule/event/reference. A scoped recipient or
supervisor may acknowledge, resolve and reopen with a reason, creating append-only
audits. Resolution changes neither accounting nor the source business condition.
A persistent resolved condition is not silently reopened by automation. Generic
ToDos can be closed independently by their recipient; resolution retains task evidence. Reminder
checks create/reuse one open generic ToDo and advance the next reminder timestamp.

Every 15 minutes, `communication.automation.scheduled_communication_cycle` runs
under a per-site Redis lock when configured. A cursor scans up to 20 accounts,
with at most 20 active communication and 20 active escalation rules. Rule overflow
raises an explicit configuration error. At most 2000 active promise/risk source records per account/customer are read;
source overflow raises an explicit workload error without silently truncating facts.
Up to 20 new source events per account/rule,
50 eligible queue entries and 50 reminders are processed per cycle. Future retries,
exhausted errors, recently claimed messages and disabled channels/rule work do not
occupy the eligible dispatch batch. Source selection and DB claim/finalization
boundaries release locks even on ineligible returns and retry confirmed transaction conflicts; the whole transport cycle is
never replayed automatically. Jobs own their commits; do not call them inside a
larger transaction. Native HTTP services never commit and require the request
owner to restart a complete request after a confirmed database conflict.

## API and access

`communication.service`: approve_template, record_contact, preview_manual,
create_manual_draft, initiate_manual, acknowledge_manual, queue_manual,
cancel_message, get_message_actions. Preview/actions are GET reads; mutations
are POST-only. Draft request_id must remain stable when retrying a request.
`communication.escalation`: preview_escalation, open_escalation, review_escalation and get_escalation_actions.
`communication.center`: get_center(customer, status, channel, start), search_customers.
Center message pages contain at most 20 rows and escalations at most 50 rows.

All native/API reads use capability/company/customer/account scope. Service-owned
records reject ordinary native create/write/delete/db_set, even with permission
bypass flags. Sharing and unrestricted export of these records are not supported.
Existing communication shares fail closed. Audit retention is separate; there is
no communication deletion/retention feature. Framework/raw-SQL administrator access
remains an operational superuser boundary.

## Verification and release gates

Tests use only a guarded private MariaDB/Redis socket site, fictional contacts,
loopback HTTP and network-free Mock. See TESTING.md and DEVELOPMENT_STATUS.md for
current exact counts, commands and outstanding gates. Release gates passed: final scoped source/native permission review, financial and
prior-phase regressions, docs/source sync and supported verified backup/deployment.
Six full accounting contents, user assignments, prior native Contact rights, owner
settings and forecasting flags are preserved. The existing scheduler advanced
only its normal last_sync/modified operational timestamps. Production APIs/jobs
were checked only in their disabled state. Phase 7 reports/analytics is next;
live provider activation remains a separate reviewed owner decision.
