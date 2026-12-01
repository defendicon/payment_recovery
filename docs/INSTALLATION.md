# Installation and configuration

## Prerequisites
A working Frappe Bench with ERPNext v16, a configured site, database backups, working workers/Redis/scheduler, and administrator access. PDF rendering must work on the target installation; XLSX export uses openpyxl. Validate dependencies and versions on a disposable site first. Clean-install and upgrade regression coverage is incomplete.

## Install on a test site
From the bench directory (replace `your-site.example` with your site name):

```sh
bench get-app https://github.com/defendicon/payment_recovery.git
bench --site your-site.example install-app payment_recovery
bench --site your-site.example migrate
bench build --app payment_recovery
bench --site your-site.example clear-cache
```

Restart processes using the deployment's normal service manager (for a production bench using supervisor, typically `bench restart`). Do not install twice. Review dependencies, migrations and app metadata at the selected revision.

## Configure
Open Payment Recovery Settings. Select the company and a leaf Receivable account belonging to it. Set minimum balance, high-priority threshold and follow-up intervals (at least one day). Configure exclusions (employee prefixes, internal customers, explicit customer names, one per line). Choose an enabled management recipient with company access and appropriate recovery permissions. Assign officers and verify access.

Keep payment matching disabled. Start recovery, credit, risk-register, aging, notification and ToDo automation disabled until previews and access checks pass. Enable only required stages. Aging thresholds must be positive; review the configured overdue, 30+, 60+, 90+ and credit thresholds. Zero-net and mismatch detectors are separately configurable.

## Upgrade
Back up database and files, review Git changes, test migration/build on staging, deploy, verify scheduler and pages, and confirm balances and flags. Never copy production credentials or customer exports into the repository. See [automation](AUTOMATION.md) and [testing](TESTING.md).
