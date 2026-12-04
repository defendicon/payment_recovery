# Payment recovery

## Accounts
Balances come from non-delinked Payment Ledger Entries for the configured company and receivable account, with posting date through today. Eligibility uses minimum outstanding and configured exclusions. Sync creates or updates recovery accounts and can settle accounts when balance is no longer positive. On Hold and Excluded are preserved by normal balance refresh. Missing ledger coverage requires review. Recovery balance is not total credit exposure.

## Follow-ups and commitments
A follow-up records contact method (phone, WhatsApp, visit, SMS or other), outcome, remarks and next date. Promise to Pay requires create-commitment authority, positive amount not above live outstanding, a non-past promised date and next follow-up no later than promised date. The account must be active. One active promise per recovery account is allowed. A refusal/dispute can raise priority to Critical.

Statuses: Upcoming, Due Today, Partially Paid, Completed, Broken Promise, Partially Paid - Overdue, Cancelled, Superseded. Legacy matching calculates remaining amount from allocations and dates; do not assume status automatically advances while matching is off.

## Allocation boundary
Legacy matching considers submitted non-opening customer Receive payments in the configured account, company and date range. Same-day and currency exceptions need review. A payment can have only one allocation record; excess cannot be split among promises. Cancelled/ineligible payments can reverse allocations in the legacy engine. It does not verify business purpose. Keep it disabled until purpose ambiguity and actual payment/cancellation tests are resolved.

## Assignment
Authorized supervisors/managers/administrators can assign eligible officers. Assignment history is recorded. Assigned-only roles must not see other customers. Management and assigned officers receive scoped reminders; assignment exceptions are reported separately.

<!-- PHASE4_V2_DOCUMENTATION -->
## Advanced recovery processing

Legacy commitments remain supported. Advanced commitments introduce
explicit purpose, title, currency and commitment type.

The supported purpose codes are:

- GENERAL_RECOVERY
- SPECIFIC_INVOICE
- OPENING_BALANCE
- SPECIAL_SETTLEMENT
- OTHER

Invoice-specific purposes require an appropriate submitted invoice.
Special settlements and other purposes require descriptive context.

Active commitments and ungenerated fixed-agreement principal reserve
customer capacity. New promises must not overbook eligible outstanding.

Confirmed payment instructions may fund eligible future installments
when advance allocation is enabled. Unrelated reservations must not
consume funds designated for another agreement.

Follow-up records remain separate from the advanced financial workflow.

See ADVANCED_COMMITMENTS and PAYMENT_ALLOCATION.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Integrated recovery operations

Customer Workspace exposes customer-specific recovery records and
available recovery actions through shared controllers.

The standalone Recovery Command Center remains available for
cross-customer collections management.

Follow-up creation and payment commitment actions retain their
existing validation and permission requirements.
