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
