# Roadmap

Current baseline: recovery, credit monitoring, Customer 360, aging intelligence and General Ledger are implemented. Documentation and regression hardening precede additional features.

| Work | Status |
|---|---|
| Documentation and operational runbook | Current |
| Basic matching and independent commitment status validation | Proposed; no activation yet |
| Recovery forecasting | Proposed |
| Communication and escalation | Proposed |
| Enterprise reporting and analytics | Proposed |
| Multi-company and fresh installation | Proposed |
| Multiple/recurring commitments, installment scheduling and purpose-based allocation | Deferred by business decision |

Prioritize actual payment/cancellation regression, permissions, aging failure reporting, safe upgrades and installation testing. Forecasts should distinguish promised amounts from statistical estimates and actual receipts. Do not present planned features as available. No delivery dates are committed.

<!-- PHASE4_V2_DOCUMENTATION -->
## Approved development sequence after Phase 4 V2

This sequence supersedes earlier sequencing where inconsistent:

1. Complete Phase 4 documentation and release verification.
2. Repository-wide UI/UX consolidation.
3. Phase 5 — Recovery Forecasting.
4. Phase 6 — Communication and Escalation.
5. Phase 7 — Reports and Analytics.
6. Phase 8 — Multi-company Management.
7. Phase 9 — Sales Blocking and Credit Enforcement.
8. Phase 10 — Final Enterprise Release.

### Mandatory UI/UX consolidation

Before Phase 5, audit the complete repository frontend.

- Correct existing functional and rendering defects.
- Introduce compact automatic live search with debounced requests,
  permission-aware results and stale-response protection.
- Resolve duplicate checkbox checkmarks at their root cause.
- Consolidate daily workflows into a unified customer workspace.
- Simplify navigation and reduce unnecessary page switching.
- Standardize dialogs, forms, tables, status badges and feedback.
- Provide reusable scoped frontend components.
- Support responsive layouts and framework themes.
- Verify existing workflows and role-specific access.

Preserve existing financial functionality and production records.
No planned feature is removed because of low current usage.

Major features remain configurable with activation separate from
availability.

Each development phase requires documentation updates, repository
synchronization and final release verification.

Outstanding validation requirements must remain visible until
completed. Avoid unnecessary micro-phases and repeated synthetic
tests that do not improve business-function verification.
