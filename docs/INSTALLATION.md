# Installation and upgrade

Use a test bench with ERPNext and a compatible Frappe v16 release supporting Sidebar and Dock.
Replace SITE with the site name. Start at the bench root.

## Existing site

Back up before switching code. Save the current commit and verify that the backup can be restored.
Keep users and scheduled workers off the site while code and metadata differ. Drain any old queued
jobs using the old version. Check for active sales controls, pending approvals, recurring schedules,
financial reviews and messages awaiting delivery. Resolve these with their owners before removing
the old version. Export historical records needed for review. Retired DocTypes lose their Desk
interfaces and Frappe may remove their metadata during migration.

```sh
bench --site SITE backup --with-files
git -C apps/payment_recovery rev-parse HEAD
git -C apps/payment_recovery fetch origin
git -C apps/payment_recovery switch feature/simple-recovery
git -C apps/payment_recovery pull --ff-only origin feature/simple-recovery
bench --site SITE migrate
bench build --app payment_recovery
bench --site SITE clear-cache
bench restart
```

The pre-migration guard checks for pending legacy work and active policies. If it stops,
return to the recorded revision and review the reported items. Do not skip the check.
After a partial or completed migration, roll back with the matching database and file backup
and the original commit. Rebuild assets, clear cache and restart services.

The earlier credit, sales enforcement, forecast, automated messaging, recurring and advanced
allocation services and jobs are retired. The basic allocation history supports optional matching
and reversal. No ERPNext invoice, payment or journal should be created by this upgrade.

## New test site with ERPNext

```sh
bench get-app --branch feature/simple-recovery https://github.com/defendicon/payment_recovery.git
bench --site SITE install-app payment_recovery
bench build --app payment_recovery
bench --site SITE clear-cache
```

Configure the default company first, then additional companies. Use a leaf receivable account
in company currency and two-decimal precision. Verify role and company permissions.

## Verification

Check the launcher, Recovery, Reports and Settings with an administrator and an assigned officer.
An existing Custom Sidebar can override standard navigation. Review only that module's customization.
Check submitted receipts and ledger balances against ERPNext, try a single promise and Save & next,
and verify the reminder schedule. Only the recovery cycle should remain registered for this app.
Test cancellation and partial payments on staging before enabling basic matching.
