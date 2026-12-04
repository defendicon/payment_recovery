<!-- PHASE4_V2_DOCUMENTATION -->

# Purpose-aware payment allocation

## Accounting boundary

Allocation records associate actual ERPNext receipts with recovery
commitments. They do not create accounting receipts.

## Payment eligibility

Validate company, customer, receivable account, currency, submitted
status, payment date and supported accounting references.

Unsupported deductions, currencies and references may require review.

## Manual allocation

Select a Payment Entry and explicit commitment amount rows.
Provide a reason and request identifier.

Validate remaining payment capacity and remaining commitment amount.
Split allocation requires its corresponding feature setting.

## Confirmed instructions

Record the payment purpose and confirmed amount, with explicit
agreement or commitment targets where required.

Invoice instructions must respect actual invoice reference capacity.
A payment cannot be automatically reassigned to an unrelated purpose.

One instruction per Payment Entry is supported.

## Automatic invoice matching

When enabled, submitted invoice references may match eligible
invoice-specific commitments.

Ambiguous, unsupported or conflicting payment history requires review.
General recovery and special settlements must not be inferred blindly.

## Advance allocation

Eligible confirmed funds may be applied to future installments.
Advance coverage must preserve unrelated reservations.

## Reversal and amendment

Reverse allocations through the authorized service with a reason.
Preserve original allocation and reversal audit fields.

Cancelled source payments require reconciliation.
Commitment received and remaining amounts are recalculated.

An amended payment is independently validated and allocated.

Completed agreements may require suspension and review when
a reversal restores unpaid installments.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Workspace integration

Payment allocation records and eligible allocation actions
are available through the shared recovery interface.

Existing payment validation, reversal and reconciliation rules
remain applicable. UI filtering is not a security boundary.
