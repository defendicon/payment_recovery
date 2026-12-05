# Customer 360

Customer 360 provides a company-scoped profile with customer search, financial exposure, approved policy, recovery status and risk overview. Sections: Overview, Invoices, Payments, Orders, Deliveries, Commitments, Follow-ups, Allocations, Risks, Aging and General Ledger.

Search and section results are permission-filtered and paginated. Company-wide recovery visibility and native document read permissions are required. Restricted sections must not be interpreted as zero balances. Invoice summaries and payment summaries are operational views, not substitutes for a historical GL statement. Payment summaries describe gross submitted receipts, not necessarily allocated recovery.

Use Aging for outstanding vouchers, due-date buckets and unapplied credits. Use General Ledger for chronological debit/credit movement and customer statements. Risk history shows persistent conditions; check detection timestamps before treating amounts as current. Open voucher links only when authorized.

Default page size for ledger is 25; default date range is the preceding month through today. See [ledger](GENERAL_LEDGER.md) and [aging](AGING_INTELLIGENCE.md).

<!-- PHASE4_V2_DOCUMENTATION -->
## Advanced recovery integration

Customer 360 provides navigation into the customer-specific advanced
recovery workspace.

Use the selected account to inspect commitments, agreement schedules,
payment instructions, allocations, lifecycle requests and reviews.

Native accounting records remain the financial source of truth.
Recovery records represent operational payment promises and their
allocation history.

The repository-wide unified customer workspace is implemented. Existing
separate pages remain available until their workflows are consolidated.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Unified Customer Workspace

Customer 360 has been reorganized into a unified workspace with
compact customer autocomplete and grouped functional sections.

Customer selection opens the profile automatically. Switching
customers refreshes the customer-specific view.

Existing financial sections, reports and operational records
remain accessible. See [UI/UX Guide](UI_UX_GUIDE.md).

Ledger and aging date defaults/maxima follow the server business date. This keeps
reports valid when a user's local calendar is already on the next day; it does
not change posting dates or the site's timezone. Future statement/report dates
remain rejected by the server.
