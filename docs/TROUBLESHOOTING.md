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

Record error type, affected module, version and steps to reproduce. Remove customer identities, secrets and financial records before filing a public issue.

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

## Analytics under development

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
