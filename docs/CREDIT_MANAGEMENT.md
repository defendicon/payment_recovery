# Credit management

Credit Management Center separates financial outstanding from unbilled Sales Order and Delivery Note exposure. Native ERPNext exposure functions are reused; the scope differs from recovery balance and can differ from strict-date ledger reports. Do not add overlapping exposure components or treat orders as invoices.

## Policies
Native credit limits and internal approved limits are displayed separately. Payment terms resolve from customer, customer group, then company. Positive approved limits produce utilization, available credit and excess; absent policy is Not Configured. Near-limit monitoring starts at 80% utilization (rounded metrics). A hold prevents policy availability in the monitoring view. Sales behavior follows the separate company sales policy, which defaults OFF.

Permanent requests record proposed limit, credit days and reason. Temporary requests provide an additional limit for a defined period (maximum 90 days), linked to the relevant permanent approval; overlapping facilities are restricted. Hold/release requests record reasons and review dates. Maker-checker approval prevents self-approval. Stale policy changes require revalidation. No automatic hold release.

## Risks
Risk codes include missing policy, exceeded/reached/near credit limit, active hold, hold review due, temporary expiry, overdue sales orders, missing payment terms, balance differences and broken commitments. Severity: Critical, High, Warning, Review. Persistent register tracks first/last detection, resolution, reopening and occurrence count. Conservative review rules avoid resolving risks from incomplete observations.

Approvals and holds do not automatically update native ERPNext credit configuration. Optional Phase9 sales enforcement is released with separate OFF policies and remains unactivated in production. See [sales enforcement](SALES_ENFORCEMENT.md). See [aging intelligence](AGING_INTELLIGENCE.md) for aging risk integration.

<!-- PHASE4_V2_DOCUMENTATION -->
## Integration with advanced commitments

Existing credit controls and recovery monitoring remain available.

Advanced commitment and agreement operations use capability checks
and customer/company scope restrictions. Independent approval
capabilities are used for controlled financial decisions.

A recovery commitment is not a credit-limit increase or a release
of an existing credit hold.

Actual sales transaction enforcement is a separately configured Phase9 feature.
Do not treat recovery promises as authorization to bypass credit policy.

Full credit workflow regression remains a release validation requirement.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Integrated customer credit operations

Customer credit information and available credit request workflows
can be accessed through Customer Workspace.

Standalone Credit Center remains available for organization-wide
monitoring and approvals. Maker-checker rules remain applicable.

Credit monitoring does not activate sales blocking.
