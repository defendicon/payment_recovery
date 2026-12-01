# Architecture

A standalone Frappe app with native Desk workspace, sidebar, dock and pages. ERPNext GL, Payment Ledger, sales and payment documents remain authoritative. No separate accounting ledger is posted by this app.

| Layer | Main modules |
|---|---|
| Recovery | recovery.py, followup.py, dashboard.py, payment_matching.py |
| Assignment and reminders | assignment-related modules, notifications.py, team_notifications.py, whatsapp.py |
| Access | security/roles.py, policies.py, document_access.py |
| Credit | credit/exposure.py, profile.py, approval.py, temporary.py, hold.py, policy.py, api.py |
| Risk | credit/risk.py, register.py, risk_api.py, alerts.py, scheduler.py |
| Aging | customer360/aging.py, credit/aging_*.py |
| Customer 360 | customer360/api.py |
| GL | customer360/ledger.py, ledger_api.py, ledger_reconciliation.py, ledger_export.py |

## Persistent documents
Payment Recovery Settings (Single); Customer Recovery Account (company/customer key); Payment Recovery Follow-up; Customer Payment Commitment; Recovery Payment Allocation; Recovery Assignment Log; Credit Limit Request; Temporary Credit Request; Credit Hold Request; Credit Risk Register (unique hashed company/customer/risk code).

Recovery account links establish operational scope; commitments link to source follow-up; allocations reference commitment and Payment Entry. Existing unique payment-entry allocation constraint prevents split allocations. Credit requests preserve decision history; permanent approvals underpin temporary facilities. Risk register tracks lifecycle with stable key and detection timestamps.

## Data flow
ERPNext accounting → scoped balance/exposure/aging reads → operational profile and risk evaluation → guarded register updates → alerts and dashboard. Ledger and exports read authoritative GL rows with permissions and date boundaries. All financial views are read-only with respect to source accounting transactions.
