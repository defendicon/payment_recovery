# Testing and verification

Observed development checks on the v16 deployment (not a portable automated test suite or unique test count):

| Area | Observed result |
|---|---|
| Aging freshness | 46 explicit checks passed |
| Scheduled aging activation | 44/44 eligible customers verified |
| Ledger calculation and independent SQL comparison | 24 explicit checks; 44/44 commercial customers reconciled |
| Native ledger identity comparison | 226/226 rows matched in commercial scope |
| Historical ledger correction | 29 checks; 220/220 statements (208 direct, 12 date-adjusted) |
| Ledger API | 72 checks passed |
| Browser | Ledger rendered; actual PDF and XLSX exports received |
| Release source audit | Compilation, JS syntax, whitespace and targeted sensitive-pattern scan passed for changed files |

Counts are historical and may overlap. Native historical comparison initially found a future-opening difference; verified adjustment corrected the diagnostic without changing accounting data. PDF download initially failed in browser handling; Fetch/Blob correction produced a downloadable PDF. Full export regression console output was not supplied.

## Reproduce on staging
Use synthetic customer and payment data. Test opening entries before/inside/after range, returns, partial credits, empty/negative balances, cancellation, default finance book, pagination, changed fingerprints and invalid inputs. Compare native and custom totals and source identities. Test assigned-only, unauthorized, field-restricted and cross-company users via actual HTTP, not only mocked permissions. Verify no unexpected accounting writes. Verify scheduler flags, locks, reruns, duplicate prevention, resolution and rollback. Test PDF page breaks and spreadsheet numeric values and formula-injection protection.

Fresh installation, migration, actual payment-to-risk resolution, large ledgers and complex Journal/foreign-currency cases remain release-hardening work. Avoid running destructive tests on production. See [limitations](LIMITATIONS.md).

<!-- PHASE4_V2_DOCUMENTATION -->
## Phase 4 V2 verification record

The following scenarios were verified in the reference environment:

| Scenario | Verification |
| --- | --- |
| Commitment capacity | Service integration |
| Fixed and running schedules | Schedule and generation checks |
| Explicit payment instructions | Financial service integration |
| Fixed invoice advances | Actual submitted reference integration |
| Zero outstanding settlement | Native invoice payment and generation |
| Payment cancellation | Native ERPNext cancellation |
| Amended payment | Native amendment and independent allocation |
| Duplicate reversal | Repeated reconciliation |
| Scheduler reconciliation | Enabled direct service transaction |
| Background workers | Actual RQ execution with features disabled |
| Financial indexes | Definition and idempotency checks |
| Monitoring interface | Authenticated administrator browser inspection |
| Sharing controls | Scoped permission checks and sharing audit |
| Legacy compatibility | Selected balance and commitment smoke tests |

The native cancellation/amendment integration passed 42 checks.
The repository source validation covered 103 Python, 23 JSON and
5 JavaScript files with no syntax errors at that checkpoint.

Financial integration transactions were rolled back.
Record counts and feature settings were checked after rollback.

Agreement approval fixtures were simulated in selected accounting
integration scenarios. Separate lifecycle approval service checks
were performed during development.

### Safe repeatable verification

On staging, reproduce commitment creation, schedule approval,
installment generation, instruction confirmation, allocation,
native payment cancellation and amendment, and financial review.

Compare customer ledger balances, invoice outstanding, commitment
received amounts, remaining amounts and active allocation totals.

Verify duplicate generation and reconciliation prevention.

Run Python parsing, JSON validation, JavaScript syntax checks and
git diff --check before release.

Do not run native accounting mutation tests on a production site
without explicit authorization and appropriate safety controls.

### Outstanding automated testing

No conventional test_*.py suite was identified at the final source
inventory. A repository-maintained automated regression suite is
still required.

Independent concurrent financial writes, full fresh installation,
enabled independent RQ transactions, authenticated restricted-user
HTTP tests and enabled browser forms remain outstanding.

The completed smoke test is not a full Phase 1–3 regression suite.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## 2026-12-04 — UI consolidation verification

Reported deployment checks:

- Site database backup completed.
- Site migration completed.
- Application asset build completed.
- Web and SocketIO restart completed.
- JavaScript syntax checks produced no reported errors.
- Python compilation completed.
- Git diff whitespace validation completed.

Operator-reported browser checks: 10 of 10 passed.

1. Customer autocomplete and direct profile opening.
2. Overview and financial balances.
3. Accounts and General Ledger.
4. Recovery and follow-up dialog.
5. Advanced commitments and agreements interface.
6. Credit profile and credit request dialogs.
7. Risk and aging reports.
8. History section.
9. Customer switching and data refresh.
10. Search controls and checkbox rendering.

Sidebar grouping and compact labels were additionally verified
through browser screenshots.

These checks are operator-reported UI verification, not an
automated test suite or complete financial transaction regression.
