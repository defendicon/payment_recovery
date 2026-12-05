# Roadmap

Current baseline: recovery, credit monitoring, Customer 360, aging intelligence and General Ledger are implemented. Documentation and regression hardening precede additional features.

| Work | Status |
|---|---|
| Documentation and operational runbook | Current |
| Basic matching and independent commitment status validation | Proposed; no activation yet |
| Recovery forecasting | Released; activation remains separate |
| Communication and escalation | Released; activation separate; mock provider only |
| Enterprise reporting and analytics | Released; bounded native reports and explicit financial definitions |
| Multi-company | Phase 8 company operations/UI/identity under QA; not released |
| Multiple/recurring commitments, installment scheduling and purpose-based allocation | Implemented in Phase 4 V2; configurable |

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

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## 2026-12-04 — UI consolidation milestone

Repository-wide UI consolidation has been implemented, deployed
and accepted through operator-reported browser verification.

Documentation and repository release verification complete
the milestone. Remaining validation requirements are retained
in LIMITATIONS.md.

Next planned development:

- Phase 5: Payment Forecasting and Recovery Planning (released).
- Phase 6: Communication and Escalation.
- Phase 7: Reports and Analytics.
- Phase 8: Multi-company Management.
- Phase 9: Sales Blocking and Credit Enforcement.
- Phase 10: Final Enterprise Release.

Do not remove planned functionality because of low current usage.
Keep feature availability separate from activation.

<!-- PHASE5_HARDENING -->
## Current authoritative phase status

Phases 1–7 are released. Phases 8–10 remain in the approved order and start after the preceding phase gates pass. See [development status and progress](DEVELOPMENT_STATUS.md).

Phase 8 configuration/native-selector foundations now have private unit/database/
HTTP/race/migration/native-form evidence. Native read scopes,87explicit API company
arguments and analytics filters are now wired with initial private integration/HTTP
evidence. Company job isolation/races/RQ, Forecast Center switching and native
consolidated currency summaries now have initial private evidence. Remaining Desk/
reference coverage and the full release gate remain ahead; Phase 9 must wait. See DEVELOPMENT_STATUS.md.
