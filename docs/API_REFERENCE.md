# API reference

Use authenticated Frappe RPC `/api/method/<dotted.method>`. GET for read-only endpoints and POST for mutations where declared. These endpoints are not anonymous APIs. Native permission and application capability checks apply. Examples below describe the current implementation, not a versioned stability guarantee.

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
