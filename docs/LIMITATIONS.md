# Current limitations and validation gaps

- One configured company/receivable account for recovery; multi-company and fresh-install/upgrade regression incomplete. Ledger covers leaf receivable accounts in that company under its own stated scope.
- Advanced multiple/recurring/purpose-based commitments and controlled allocation are implemented and separately configurable. Legacy matching stays disabled in the validated deployment. Unsupported currency/reference conditions require review. Recovery status may remain stale while reconciliation is off.
- Credit policies and holds are monitoring only; no automatic ERPNext sales blocking or native limit update.
- Aging independent coverage supports verified company-currency invoice/payment cases, not all journal/FX/complex cases. Persistent mismatch reporting is limited by guarded eligibility. Immediate failed-assessment health and alert aggregate freshness need hardening; stale dashboard amounts remain visible. Do not use the weaker legacy aging APPLY path.
- Historical reports reflect current accounting records, not immutable past snapshots. Native payment schedule details may change. Statement fingerprints are request-time checks, not snapshots.
- Ledger supports selected voucher types; complex Journal Entry scenarios and foreign-currency handling remain limited. Row limits: 20,000 ledger / 10,000 export. Large-data performance unverified.
- Actual restricted-user HTTP coverage, full export regression output, cross-company tests and real payment/cancellation-to-risk lifecycle tests are incomplete. Browser print and filter interactions are not all independently confirmed.
- PDF uses a generic company header; letterhead, consolidated customer statements and repeated customer metadata on every page are optional future enhancements.
- Public release pattern scan is not a full security audit. Review repository history and metadata, HTTPS and cache/privacy configuration before broader rollout.

<!-- PHASE4_V2_DOCUMENTATION -->
## Phase 4 V2 release limitations

This release represents a core-functionality-verified development
milestone, not an unrestricted production certification.

Outstanding verification includes:

- Independent simultaneous financial write transactions.
- Full legacy-version upgrade fixtures beyond the isolated fresh install.
- Complete migration and upgrade testing.
- Enabled financial processing through an independent RQ worker.
- Authenticated restricted-user HTTP and alternate access paths.
- Enabled operational browser forms and populated advanced registers.
- Complete Phase 1–3 functional regression coverage.
- Complete prior-phase coverage beyond the maintained Phase 5 suites.
- Installation compatibility beyond the reference MariaDB environment.

Actual zero-outstanding accounting settlement was verified.
The corresponding stored Settled-account transition was not covered
by that specific native accounting test.

One confirmed instruction is supported per Payment Entry.
Multiple purposes require explicit controlled allocation handling.

Unsupported currency, deduction or reference conditions may require
financial review rather than automatic matching.

Recovery reconciliation is scheduler-driven or explicitly requested;
native cancellation does not guarantee immediate recovery reversal
when reconciliation is disabled.

Acknowledging a financial review does not resolve its accounting cause.

### Known frontend limitations

The UI consolidation added shared search, grouped navigation and
workspace panels. Complete enabled operational-form, responsive and
cross-theme coverage remains outstanding.
Do not interpret monitoring-mode browser verification as complete
frontend acceptance.

Advanced functionality remains separately configurable. Availability
must not be confused with activation.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## UI consolidation validation boundary

The operator completed the browser checklist, but the following
remain outstanding:

- Restricted-user authenticated HTTP verification.
- Comprehensive enabled advanced-dialog transaction regression.
- Independent concurrent financial write verification.
- Full Phase 1–3 regression.
- Full legacy-version upgrade fixture verification.
- Independent enabled financial RQ execution.
- Broader operational integration/browser coverage beyond forecasting.
- Fully bounded database pagination for customer search.
- Comprehensive responsive and cross-theme browser testing.

Previously documented limitations remain applicable unless
independently verified and explicitly closed.

The milestone does not certify unrestricted production readiness.

<!-- PHASE5_HARDENING -->
## Phase 5 release limitations

Phase 5 remains verification pending until source synchronization and deployment gates close. Isolated forecast concurrency, restricted HTTP/API/share/export, enabled forecasting RQ/retention, fresh install/repeated migrations and populated browser checks pass; these results do not certify every prior financial workflow. No audit evidence purge policy is implemented. Full evidence and remaining gates are maintained in [development status](DEVELOPMENT_STATUS.md).
