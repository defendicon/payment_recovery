# Credit management

Credit Management Center separates financial outstanding from unbilled Sales Order and Delivery Note exposure. Native ERPNext exposure functions are reused; the scope differs from recovery balance and can differ from strict-date ledger reports. Do not add overlapping exposure components or treat orders as invoices.

## Policies
Native credit limits and internal approved limits are displayed separately. Payment terms resolve from customer, customer group, then company. Positive approved limits produce utilization, available credit and excess; absent policy is Not Configured. Near-limit monitoring starts at 80% utilization (rounded metrics). A hold prevents policy availability in the monitoring view, not ERPNext sales transactions.

Permanent requests record proposed limit, credit days and reason. Temporary requests provide an additional limit for a defined period (maximum 90 days), linked to the relevant permanent approval; overlapping facilities are restricted. Hold/release requests record reasons and review dates. Maker-checker approval prevents self-approval. Stale policy changes require revalidation. No automatic hold release.

## Risks
Risk codes include missing policy, exceeded/reached/near credit limit, active hold, hold review due, temporary expiry, overdue sales orders, missing payment terms, balance differences and broken commitments. Severity: Critical, High, Warning, Review. Persistent register tracks first/last detection, resolution, reopening and occurrence count. Conservative review rules avoid resolving risks from incomplete observations.

Approvals and holds are monitoring only. Native ERPNext credit configuration is not automatically updated. Sales blocking is disabled/not implemented. See [aging intelligence](AGING_INTELLIGENCE.md) for aging risk integration.
