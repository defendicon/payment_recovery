<!-- PHASE4_V2_DOCUMENTATION -->

# Lifecycle management and approvals

## Controlled operations

Commitments support controlled cancellation, rescheduling and
eligible amount revision.

Agreements support lifecycle transitions including suspension,
resumption, cancellation, expiration, completion and schedule revision.

Availability depends on configured features and financial state.

## Maker-checker workflow

1. Select the relevant commitment or agreement.
2. Preview the proposed change.
3. Enter the reason and required parameters.
4. Submit a lifecycle request with the expected fingerprint.
5. An independent authorized reviewer approves or rejects.
6. The service revalidates current state before applying the change.

A requester cannot approve their own request.
Stale snapshots require renewed review.

## Financial integrity

Amount changes must respect received payment history.
Recurring installment principal is controlled by its agreement.

Schedule revision preserves historical installments and creates a
successor agreement for the revised future schedule.

Cancellation does not erase historical payment or allocation records.

## Financial reviews

Inspect the source record and review reason.
Resolve the underlying accounting or configuration issue.
Acknowledge the review with an appropriate reason.

Acknowledgement is not an accounting correction or automatic
approval of a lifecycle change.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Workspace integration

Lifecycle approvals and recovery history remain accessible
through the consolidated customer workspace and existing registers.

Maker-checker and fingerprint validation remain server-side
requirements.
