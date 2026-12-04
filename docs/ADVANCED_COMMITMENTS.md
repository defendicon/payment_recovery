<!-- PHASE4_V2_DOCUMENTATION -->

# Advanced commitments

## Purpose

Advanced commitments record customer payment promises without
posting accounting entries.

## Commitment types

Legacy, One-time and Recurring Installment commitments are supported.

## Creating a commitment

1. Select an eligible customer recovery account.
2. Enter a title, promised amount and due date.
3. Choose the payment purpose.
4. Select the invoice where the purpose requires one.
5. Provide descriptive context for special arrangements.
6. Preview capacity and submit through the authorized service.

New promises cannot exceed available financial capacity.
Existing active commitments and reserved fixed agreements are
included in capacity calculations.

## Payment purposes

GENERAL_RECOVERY is general customer recovery.

SPECIFIC_INVOICE targets a submitted non-opening invoice.

OPENING_BALANCE targets an eligible opening invoice.

SPECIAL_SETTLEMENT and OTHER require explicit descriptive context.

## Status lifecycle

Upcoming, Due Today, Partially Paid, Broken Promise,
Partially Paid - Overdue and Completed represent financial status.

Cancellation and supersession are controlled lifecycle outcomes.

## Operational rules

Do not mark a promise received solely because a customer balance
decreased. Validate and allocate eligible actual payments.

Use lifecycle requests for controlled changes rather than editing
financial fields directly.

See PAYMENT_ALLOCATION and LIFECYCLE_MANAGEMENT.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Workspace integration

Advanced commitment registers and eligible actions are available
through the shared recovery controller and customer workspace.

Feature flags and backend validation remain authoritative.
Disabled advanced features are not activated by the UI upgrade.
