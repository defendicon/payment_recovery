<!-- PHASE4_V2_DOCUMENTATION -->

# Recurring payment agreements

## Agreement models

Fixed Outstanding reserves an agreed principal amount.
Installments reduce the ungenerated reservation as they are created.

Running Business generates eligible recurring installments against
available customer capacity without reserving a fixed total upfront.

Running Business does not reserve a specific invoice.

## Scheduling

Daily, weekly and monthly recurrence are supported.
Schedules include interval, date range, working days and exclusions.

Fixed agreements adjust the final installment to match the agreed
principal. Monthly dates use controlled calendar handling.

## Approval and activation

1. Select the customer recovery account.
2. Configure model, amount, dates, frequency and purpose.
3. Preview the schedule and its fingerprint.
4. Submit the agreement for approval.
5. Obtain independent authorized approval.
6. Activate the approved agreement.
7. Generate due installments manually or through enabled automation.

Configuration snapshots are preserved and verified before generation.

## Advance payments

Confirmed agreement-specific payment instructions may fund generated
installments when advance processing is enabled.

Fixed invoice advances require actual matching payment references.
Unrelated customer or invoice reservations must remain protected.

## Lifecycle

Agreements may be suspended, resumed, cancelled, expired or completed
through controlled lifecycle decisions.

Schedule revision creates a successor agreement while preserving
the generated installment history of the original.

See LIFECYCLE_MANAGEMENT.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Workspace integration

Recurring agreements can be accessed through customer-specific
recovery workflows, subject to configuration and permissions.

Schedule generation, financial previews and approval requirements
remain unchanged by the frontend consolidation.
