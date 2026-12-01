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
| Sales blocking | Not implemented |
| Multiple and recurring commitments | Deferred |

## Documentation

- [Installation](docs/INSTALLATION.md)
- [User guide](docs/USER_GUIDE.md)
- [Recovery management](docs/PAYMENT_RECOVERY.md)
- [Credit management](docs/CREDIT_MANAGEMENT.md)
- [Customer 360](docs/CUSTOMER_360.md)
- [Aging intelligence](docs/AGING_INTELLIGENCE.md)
- [General Ledger](docs/GENERAL_LEDGER.md)
- [Automation](docs/AUTOMATION.md)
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
