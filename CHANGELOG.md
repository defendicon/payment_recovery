# Release history

This records development milestones, not semantic-version releases.

## 2026-12-01 — `29ffc70`
- Customer 360 General Ledger: strict posting-date balances, source permissions, pagination and voucher filtering.
- Native and historical reconciliation, including separately verified future opening-entry adjustments.
- PDF, XLSX and print preview; authenticated browser Blob downloads.

## 2026-12-01 — `c3fded1`
- Aging risk intelligence, independent voucher verification and sales return support.
- Guarded risk lifecycle, scheduler integration, freshness metadata and management alert integration.

## 2026-12-01 — `3586b46`
- Advanced receivable aging and Customer 360 aging interface.

## Earlier milestones
- Recovery accounts, follow-ups, one-time commitments, assignment and reminder automation.
- Credit exposure monitoring, permanent and temporary approval requests, hold/release workflows and risk register.
- Customer 360 financial and operational sections.

Multiple/recurring commitments were audited but deferred without implementation. See [limitations](docs/LIMITATIONS.md) for outstanding validation.

<!-- PHASE4_V2_DOCUMENTATION -->
## 2026-12-03 — Phase 4 V2 development milestone

Added advanced commitments, recurring agreements, installment generation,
purpose-aware allocation, confirmed advances, lifecycle approvals,
schedule revision, financial reviews and Advanced Recovery Center.

Added scoped master access, document-sharing protections, financial
current-read locking and six reproducible database indexes.

Verified native ERPNext payment submission, cancellation, amendment,
scheduler-driven reversal, fixed invoice advance generation and
actual zero-outstanding invoice settlement using rollback-only
integration transactions.

Verified scheduler registration and disabled-state RQ execution.

Preserved existing Phase 1–3 records and accounting behavior.

Advanced production features remain disabled in the verified deployment.
See TESTING and LIMITATIONS for validation boundaries.

Known frontend usability and rendering issues are scheduled for
repository-wide UI/UX consolidation before Phase 5.
