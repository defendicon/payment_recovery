# General Ledger and customer statements

The ledger reads non-cancelled GL Entries for one customer and the configured company's leaf receivable accounts. It includes common and default finance-book entries, uses company currency, and checks complete permission coverage including source vouchers. Supported source types: Sales Invoice, Payment Entry, Journal Entry (matching customer/account lines; broader complex and foreign-currency cases remain outside the verified scope).

## Calculation
Opening = debit minus credit before From Date. In-period movement includes opening invoices posted within the period. Closing = opening + period debit - period credit. Running balance follows posting date, creation and GL identity. Negative balances represent customer credit. Future entries are excluded even if marked opening.

## In the recovery screen
Choose Ledger, set the period and select Apply. The statement shows opening and closing balances
and paged entries. If the statement changes while paging, apply the dates again. Server-side PDF
and spreadsheet exports remain available to authorized clients through the ledger export endpoint.

## Native reconciliation
Administrator-only internal diagnostics compare native GL totals and transaction identities. Native opening entries may appear after the selected end date; a verified source adjustment is reported separately, preserving original totals. Statuses: RECONCILED, RECONCILED_WITH_DATE_ADJUSTMENT, REVIEW_REQUIRED. No accounting entry is modified. Historical output reflects current ledger state (including later backdated changes), not a frozen historical snapshot.

<!-- PHASE4_V2_DOCUMENTATION -->
## Advanced allocation accounting boundary

Recovery allocations do not create or modify GL entries.

Submitted ERPNext Payment Entries and Payment Ledger Entries remain
the accounting source of truth.

Advanced matching validates actual payment references, customer,
company, account, currency and eligible payment capacity.

Cancellation of a native Payment Entry is followed by recovery
reconciliation. Related allocations are reversed without deleting
their audit history, and affected commitments are recalculated.

Amended payments have independent document identities and must be
validated before allocation.

Native payment submission, cancellation, amendment and full invoice
settlement were verified in rollback-only integration transactions.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Workspace integration

General Ledger is available through the Accounts section of the
Customer Workspace. Voucher filtering uses compact live search.

Existing posting-date, opening balance, reconciliation, export
and permission requirements remain applicable.

## Phase 10 journal permission correction

Journal tables are authorized using the native Table field read permlevel and
child scalar fields, alongside parent document/company/customer access. A Table
is intentionally absent from Frappe's scalar permitted-field list; that omission
must not deny otherwise authorized statements. Isolated native statement/filter/
pagination/fingerprint/cancellation tests, named HTTP/XLSX and actual named-browser
Excel download/mobile checks pass. This change does not grant source permissions.
