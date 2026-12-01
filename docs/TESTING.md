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
