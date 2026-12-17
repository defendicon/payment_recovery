# Payment Recovery for ERPNext

This app uses the Frappe v16 Sidebar and Dock metadata format. It opens directly in the daily queue.

| Menu | Features |
| --- | --- |
| Recovery | Customer balances, call and manual WhatsApp reminder, one-step follow-up and promise, invoices, payments and ledger |
| Reports | One company-scoped summary of balances, open promises, submitted receipts, missed follow-ups and officer activity |
| Settings | Company setup, users, reminders and officer assignment |

Read the [user guide](docs/USER_GUIDE.md), [installation and upgrade instructions](docs/INSTALLATION.md)
and [ledger notes](docs/GENERAL_LEDGER.md).

Payment Recovery never posts a receipt. Payment Received records a conversation outcome.
The single scheduled recovery cycle handles balance sync, optional reminders and optional basic matching.
Matching is off by default. Same-day payments and unsupported currencies require review.
Keep matching off when migrating historical allocations until the company's data has been reconciled.

## Testing

Run Python unit tests from a bench environment with this checkout on its Python path.
Run browser tests with Playwright and jQuery 3 on the Node module path. PR_QA_PLAYWRIGHT
and PR_QA_CHROME optionally identify a Playwright module and Chromium executable.

```sh
python -m unittest discover -s payment_recovery/tests -p 'test_*.py'
node --test payment_recovery/tests/company_panels.test.cjs
node payment_recovery/tests/browser_simple_recovery.cjs
```

The browser fixture uses sample data. Test site migration, scheduler, permissions, assignment
and payment reversal on a restored staging site before rollout.
