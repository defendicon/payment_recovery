# Troubleshooting

| Symptom | Action |
|---|---|
| Access denied | Check application role, enabled user, company/customer access and native DocType/field/voucher permissions. Do not bypass checks. |
| Ledger differs from credit exposure | Compare scope, as-of date, finance book and unbilled orders/deliveries. |
| Historical native GL differs | Check future-dated opening rows using Administrator-only diagnostic reconciliation. Do not change posting dates to force agreement. |
| Statement changed | Reload the full statement, then paginate/export again. |
| Aging stale | Check scheduler, workers, feature flags, verification coverage and logs. Stored amounts may be old. |
| PDF download fails | Check browser Network/Console, session and download manager; confirm PDF rendering. Use current authenticated Blob handler. |
| Print preview blocked | Allow pop-ups for the trusted site. |
| UI old after deployment | Build assets, clear site cache, hard refresh, restart services if required. |
| Commitments not updating | Legacy matching is disabled by design in current deployment; do not turn on without testing. |
| Frappe v16 rejects SQL function strings | Use supported query-builder syntax or scoped parameterized SQL/Python aggregation in diagnostics. |
| Two-decimal precision compatibility error | Review native Currency Precision, the selected number format and explicit precision on consumed amount fields. Keep affected automation/sales modes OFF. Do not change accounting settings or historical amounts to bypass the check. |

Record error type, affected module, version and steps to reproduce. Remove customer identities, secrets and financial records before filing a public issue.

Precision incompatibility is a configuration/compatibility error, not a transient
transaction conflict. Repeated requests do not fix it. Native configuration and
historical documents remain available for an authorized review. Dependency audit
findings likewise require the [supported remediation gate](DEPENDENCY_REVIEW.md);
an isolated candidate passing tests does not upgrade or clear the installed bench.

<!-- PHASE4_V2_DOCUMENTATION -->
## Advanced commitment troubleshooting

### Feature disabled

Inspect Payment Recovery Settings and required feature dependencies.
Scheduler registration alone does not activate a feature.

### Capacity or reservation error

Inspect live accounting outstanding, active commitments and
ungenerated fixed-agreement principal.

Do not bypass validation or force financial values directly.

### Payment purpose mismatch

Verify submitted Payment Entry references and explicit instruction
targets. Do not allocate unrelated invoice payments automatically.

### Cancelled payment still appears received

Run authorized reconciliation or inspect the configured advanced
matching scheduler. Check the reversal history and financial reviews.

### Agreement fingerprint mismatch

Refresh the record and inspect the immutable configuration.
Do not directly edit snapshot fields.

### Financial lock timeout

Inspect accounting and recovery transaction activity.
Retry the entire operation after rollback where appropriate.
Do not disable locking or globally change isolation to bypass errors.

### Index definition mismatch

Inspect the required columns and existing index definition.
Resolve the schema conflict through a controlled migration.

### Search and checkbox rendering

Compact automatic live search and checkbox rendering corrections
are planned in the repository-wide UI consolidation stage.
Known frontend issues are not resolved by this milestone.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## UI consolidation troubleshooting

### Customer search import error

For the tested Frappe v16 implementation, get_permitted_fields
is imported from frappe.model rather than frappe.permissions.

### Multiple checkbox checkmarks

Custom input padding and theme background rendering can conflict.
Application-scoped checkbox styling corrects the affected custom
controls without globally changing native ERPNext forms.

### Updated assets not appearing

Confirm source changes, rebuild application assets, clear the
site cache and restart the deployment's web services when needed.

### Sidebar sections missing

Verify Section Break records and child=1 on nested links.

A Custom Sidebar can override the standard Sidebar even when
the standard database records are correct. Inspect the affected
module and user scope. Back up the conflicting customization
before removing or resetting it.

Reload the session. Do not delete unrelated sidebar records.

<!-- PHASE5_HARDENING -->
## Forecast troubleshooting

A disabled job can mean any required master/dependency flag is OFF. Invalid retention values must be corrected through authorized settings; the upgrade preserves explicit values. Integrity errors require investigation, never manual payload rewriting. Missing retention audit schema means migration has not been deployed; keep retention OFF. Snapshot duplicates return the existing immutable period record. Follow [deployment and limitations](FORECASTING.md).

### MariaDB transaction conflicts

Error 1020 (`QueryDeadlockError`) under MariaDB snapshot isolation requires a
new transaction. Recovery scheduler entry points retry the entire job unit
with rollback and bounded backoff. Interactive API clients must restart the
whole request after a confirmed conflict, never replay only the failed SQL or
continue a stale document. Savepoints may already be gone after an InnoDB
deadlock; assignment and retention preserve the original conflict instead of
masking it with missing-savepoint error 1305. Unknown network failures are not
automatically replayed. Never change production isolation to make a test pass.

## Phase 6 communication (released)

- Disabled: inspect the company policy and the separate flags; availability does
  not authorize activation. Disabled provider has no live transport to configure.
- Consent/contact changed: check current native Customer/primary Contact links,
  unsubscribe state, dedicated scope and recorded evidence; create a new draft
  after reconfirming consent rather than retargeting historical content.
- Legacy Contact/communication shares: access fails closed; review them through
  authorized administration. Do not bulk-delete shares to make a test pass.
- Unknown: provider acceptance is uncertain or a durable claim was abandoned.
  Reconcile authenticated provider evidence. Do not automatically resend.
- Failed: only explicit rejection gets bounded backoff. Exhausted attempts require
  review; provider delivery failure after acceptance is not automatically replayed.
- Stale hooks/permissions: clear cache and reload the affected web/workers. The
  isolated HTTP suite caught a cached pre-change Python hook module after migration.
- Callback missing configuration: pass its ID in the URL query. Frappe JSON parsing
  replaces form_dict, so the callback reads query arguments from the request itself.

See [communication guide](COMMUNICATIONS.md) for state/protocol details.

## Analytics

A source-limit error requires narrower filters, not a higher silent truncation cap.
An empty later page can have nonzero filtered summaries; select page 1. Native source
permission denial is deliberate even when the report itself is visible. Snapshot
company observations reject customer/officer/priority filters; use target/customer
reports for that scope. Date defaults use the server date to avoid user-timezone
future-date errors. Restart the isolated test web process after Python hook/module
changes; syntax checks cannot prove it loaded new code. Keep production reloads
behind the verified phase deployment procedure. See [Analytics](ANALYTICS.md).

For current credit positions, use today as As Of and refine customer/priority filters
if over 100 accounts. A native source access denial can mean a hidden GL voucher,
order, delivery, billing invoice or credit decision; grant only intended native
rights. Multiple active temporary facilities need management review. Missing approved
limits remain unknown even when a native ERPNext credit limit exists.

## Phase 8 configuration diagnostics

- “Edit the default company” means that company is managed by the original Single;
  do not create a duplicate additional-company record.
- “Existing configuration source” prevents rebinding the Single onto a company that
  already has an authoritative additional-company record. Do not bypass validation
  or delete configuration history to resolve this.
- Receivable/currency configuration errors require a company-exact leaf Receivable
  account in company currency. Current account metadata is checked again on reads.
- Missing selector companies can reflect native Company permission or execution
  scope; guessed IDs, customer sharing and unauthorized defaults confer no access.
- MariaDB 1020/lock conflicts must reach the request/job owner, which rolls back and
  rebuilds the whole transaction before bounded retry. Savepoint retry is insufficient.

Operational company switching and scheduler integration are released. Diagnose
issues using scoped read-only checks; preserve production flags and accounting/settings.

Company APIs deny an unauthorized default rather than silently choosing
a different permitted company. Pass an explicit permitted company where supported;
reports use Company in filters. Native Company and Customer User Permissions must
both permit the shared customer/account. Do not remove scope checks to resolve a403.
Company context conflicts require a new correctly scoped request, not fallback.

- Company job PARTIAL_FAILURE: inspect the company-keyed results and sanitized
  Error Log. Completed companies remain committed; investigate the failing company
  rather than replaying an entire communication cycle. An empty registry is DISABLED.
- Old/new scheduled methods together: complete the supported selected-site migration
  and verify hooks/job synchronization; do not manually invoke enabled production jobs.
- Forecast company unavailable after permission revocation: the picker stays empty
  and clears old financial content. It never silently switches a revoked identity.
- Consolidated amounts stay separate by currency. Blank disabled rows are unavailable;
  do not add currencies or treat blanks as measured zero. Refine selections above20.

Private QA metadata setup must use the guarded fixture-context helper or supported
migration. A direct developer-mode Workspace import can invoke native source export/
delete hooks; preserve/review the source checkpoint and verify Workspace bytes.
A Desk API token does not establish the normal browser session lifecycle: use a
real synthetic login for browser checks. Neither issue justifies production settings
changes or enabled production tests.

If Phase8 identity migration reports duplicate pairs or incomplete identities, stop
the deployment and review the aggregate gate privately. Do not delete/merge accounts
or rewrite recovery keys to pass it; historical references require a separately
reviewed decision. Native account company/customer/key are immutable after creation.
An additional-company-only user sees only permitted selector metadata; omitting
company in an API request still resolves the default and can be denied. Choose the
company explicitly. A new install uses Recovery Configuration's initial Single
setup action, which is unavailable when an existing default is merely unauthorized.

## Phase 9 operational diagnostics released

No production activation is authorized. A rejection's codes identify configured
conditions; request a bounded document exception from a different approver rather
than suppressing native checks. A changed draft/policy, expired request, revoked
reviewer or insufficient maximum exposure requires a fresh request. Native ERPNext
credit failure remains independent. Monitor private `recovery_sales` logs for
`SALES_BLOCKED` and `SALES_REJECTION_AUDIT_FAILED`; a storage outage cannot guarantee
DB audit persistence. Never commit the sales transaction after catching a rejection.


## Phase10 assessment health and statement diagnostics (unreleased)

A pending-verification warning means stored aging risks are excluded from current
KPI/alert amounts. Review latest customer/company assessment health and native source
coverage; an old detection timestamp alone is insufficient. Missing/review/failed/
superseded health is not settlement. Existing management review ToDos remain open
when evidence is unavailable. Never clear or forge health/detection timestamps to
hide a failed assessment; fix the source cause and use the normal authorized cycle.

SCHEMA_NOT_READY during a source upgrade performs no aging risk writes. Complete
the supported selected-site migration after verified backup, clear cache and reload
fresh code through the documented deployment gate. Migration creates no successful
health evidence or activation. Do not run an enabled production QA job to populate
health. If sanitized failure health cannot persist, the stage/cycle must fail.

A journal statement denial requires parent document, Table permlevel and child scalar
access as well as company/customer/account scope. Table fields are deliberately absent
from native scalar field lists; the shared helper checks them separately. Export
fingerprints detect changed source facts. Monitoring labels describe this operation;
actual sales modes follow the separate company/document policy.

### Calendar mismatch or mobile forecast chart errors

Customer 360 ledger/aging and Forecast Center performance use the boot server day
for report dates. After deploying updated assets, reload Desk if a long-lived
session still offers a future report date. Preserve the site's timezone and native
posting dates; do not adjust accounting to match a browser clock.

Forecast Center disposes its native chart before refresh, company changes and
page hide. If mobile resize raises an SVG `removeChild` error, verify the deployed
page source/asset version and collect the full stack. The isolated regression
retains strict zero-error checks under a300ms native mobile-chunk delay.

### Full-stack backup exits after writing artifacts

Treat a nonzero process exit as a failure even if it printed PASS or wrote files.
Retain the original log and validate the complete SQL gzip, every regular archive
member and exact configuration separately. Never replay a committed fixture or
reinstall a namespace to obtain a clean exit.

Private full-stack QA reproduced `gilstate_tss_set` at interpreter shutdown with
DuckDB1.4.5/Python3.14 and GC freezing. A fresh supported backup owner which does
not load analytics controllers exits normally; closing Redis's owned listener
alone does not fix the mixed-process failure. The documented GC tuning option
passes limited private fork probes, but requires review before any live worker
configuration change. See [runtime evidence and limits](DEPENDENCY_REVIEW.md).

### Hashed asset404 despite matching page source

Inspect HTTP Link preload URLs as well as HTML, boot JSON and the asset manifest.
A browser can request a stale preload even when the script/link tags select the
current build. The isolated combined-build probe found 11 such requests; CDP
initiators, response asset paths and native response construction identified the
separate preload headers. Preserve failed evidence and verify actual requested
bytes against the intended manifest. A private response adapter is QA tooling;
production still requires the normal reviewed build/cache/reload and served-byte
gate. Do not suppress 404s to make a browser check pass.
