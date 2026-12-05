# Payment Recovery for ERPNext

A standalone Frappe application for customer collections, credit-policy monitoring and financial visibility in ERPNext.

Documentation baseline: commit `29ffc706786b4eb8bb6bf8ba9bfd86a5173a2afc` (2026-12-01). Developed and exercised on Frappe/ERPNext v16. This is not a certification of compatibility with other versions.

## Features

| Module | Availability |
|---|---|
| Recovery accounts, officer assignment, follow-ups, one-time commitments | Implemented |
| Recovery reminders and ToDo tasks | Implemented; configurable |
| Credit exposure, approval requests, temporary facilities and holds | Implemented; monitoring only |
| Credit risk register and management alerts | Implemented; configurable |
| Customer 360 | Implemented |
| Native receivable aging and independently verified aging risks | Implemented; configurable |
| Customer General Ledger, PDF, XLSX and print preview | Implemented |
| Legacy automatic payment matching | Implemented; keep disabled pending further verification |
| Communication and escalation | Released in Phase 6; separate automation gates OFF by default; live provider unavailable |
| Reports and analytics | Released; six scoped native reports, current credit positions and bounded exports |
| Sales blocking | Phase 9 released; separate policies default OFF; activation remains separate |
| Multiple and recurring commitments | Implemented; configurable |

## Documentation

- [Installation](docs/INSTALLATION.md)
- [User guide](docs/USER_GUIDE.md)
- [Recovery management](docs/PAYMENT_RECOVERY.md)
- [Credit management](docs/CREDIT_MANAGEMENT.md)
- [Customer 360](docs/CUSTOMER_360.md)
- [Aging intelligence](docs/AGING_INTELLIGENCE.md)
- [General Ledger](docs/GENERAL_LEDGER.md)
- [Automation](docs/AUTOMATION.md)
- [Communication and escalation](docs/COMMUNICATIONS.md)
- [Analytics development and metric definitions](docs/ANALYTICS.md)
- [Multi-company management](docs/MULTI_COMPANY.md)
- [Sales enforcement](docs/SALES_ENFORCEMENT.md)
- [Security](docs/SECURITY.md)
- [Architecture](docs/ARCHITECTURE.md)
- [API reference](docs/API_REFERENCE.md)
- [Testing](docs/TESTING.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Limitations](docs/LIMITATIONS.md)
- [Roadmap](docs/ROADMAP.md)
- [Release history](CHANGELOG.md)

## Accounting boundary

ERPNext remains the accounting system of record. Recovery records, approvals and risk alerts do not themselves post invoices, payments or journal entries. Credit approvals are internal monitoring policies, not native ERPNext credit-limit changes. Review permissions, backups and test results before enabling automation.

<!-- PHASE4_V2_DOCUMENTATION -->
## Phase 4 V2 — Advanced commitments and recovery management

The application includes configurable advanced recovery functionality:

- Multiple purpose-aware customer commitments.
- Fixed Outstanding and Running Business recurring agreements.
- Daily, weekly and monthly installment scheduling.
- Explicit payment purpose confirmation.
- Invoice-specific, opening-balance and general recovery allocation.
- Split allocations and confirmed advance payment utilization.
- Controlled cancellation, rescheduling and agreement revisions.
- Independent maker-checker approvals.
- Financial review and reconciliation registers.
- Scheduled installment generation and payment reconciliation.
- Advanced Recovery Center with customer-specific monitoring.

Advanced features are separately configurable. Installation does not
require enabling them. Legacy and advanced matching modes must not
operate simultaneously.

This milestone has verified core financial workflows but is not an
unrestricted production-readiness certification.

### Advanced documentation

- [Advanced commitments](docs/ADVANCED_COMMITMENTS.md)
- [Recurring agreements](docs/RECURRING_AGREEMENTS.md)
- [Payment allocation](docs/PAYMENT_ALLOCATION.md)
- [Lifecycle management](docs/LIFECYCLE_MANAGEMENT.md)
- [Current limitations](docs/LIMITATIONS.md)

UI/UX consolidation and Phase 5 forecasting are released; activation remains owner-controlled.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Unified Customer Workspace

The application provides a consolidated customer workspace with
a reusable customer autocomplete, compact live search controls,
grouped financial and operational sections, integrated recovery
and credit workflows, and simplified navigation.

The UI consolidation milestone was deployed on Frappe 16.53.0
and ERPNext 16.52.1 on 2026-12-04.

See [UI/UX Guide](docs/UI_UX_GUIDE.md) for usage, architecture,
verification boundaries and troubleshooting.

<!-- PHASE5_HARDENING -->
## Phase 5 — released

Forecasting, targets, immutable snapshots and audited retention are released with isolated regression and production deployment verification. Production activation remains separate. Read the [forecast guide](docs/FORECASTING.md) and [verified development status](docs/DEVELOPMENT_STATUS.md).

## Phase 8 — released

Company-aware configuration, native/API/report/job isolation, company selectors,
immutable account pair identity and separate-currency consolidation are released.
The default company retains its authoritative Single settings without copied values.
Fresh installs, repeated migrations, isolated native/HTTP/RQ/browser/race tests and
selected production deployment/preservation gates pass. Availability does not activate
any company policy. See [multi-company management](docs/MULTI_COMPANY.md) and
[verified development status](docs/DEVELOPMENT_STATUS.md).

## Phase 9 — released

Optional company sales policies, native lifecycle/reopen enforcement, approved
one-document exceptions and immutable decision evidence are released.
No production policy is installed or activated; defaults are OFF. See
[sales enforcement](docs/SALES_ENFORCEMENT.md) for supported scope and limitations.


## Phase10 — final verification in progress

Product-wide hardening adds corrected journal field authorization, independent
allocation races and durable aging assessment health. Current KPI/alert amounts
exclude stale or unverified aging evidence while retaining risk history. Final
runtime advisory, exact-source regression/fresh/migration/deployment and release
artifact gates remain open. Production activation is still separate. See
[the exact continuation checkpoint](docs/DEVELOPMENT_STATUS.md).
