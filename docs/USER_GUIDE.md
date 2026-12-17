# User guide

Open Payment Recovery from Desk or choose Recovery to go directly to Simple Recovery. Available pages depend on role and document permissions.

## Simple Recovery

Payment Recovery Center opens in Simple Recovery. Search or filter the queue,
then choose a customer. Missed follow-ups appear first. Review the balance,
last payment, the active promise and five recent conversations.
Call a displayed mobile number or open WhatsApp to review a reminder.
Opening a contact option does not record a follow-up.

Expand Pending Sales Orders to see order dates, billed percentages and remaining amounts.
Expected balance adds the unbilled share of submitted, non-closed orders in company currency
to the current receivable balance at selection time. The queue uses the last sync.
Incomplete order access hides the estimate. Pending orders do not change the ledger or promise limit.

Cancel resets the selected customer's unsaved follow-up to the default method and date.
It leaves saved records and other customer drafts untouched.

Choose an outcome and save. Phone Call and tomorrow are the defaults.
For Promise to Pay, enter the amount or choose Full balance. One date
sets both the promise and next follow-up. Other requires a note. For all
other outcomes the selected response supplies the default remarks.
Save & next moves to the next customer in the filtered queue, wrapping
at the end. Unsaved notes stay with their account while switching customers
on this page. They are lost when leaving the page or changing companies.

Payment Received records a report only. Verify the Payment Entry in ERPNext.


Use Invoices, Payments and Ledger below the form to review visible documents without leaving the queue.
Access depends on native permissions. Invoices show submitted amounts in company currency. Payments show
submitted non-opening customer receipts. Ledger shows all verified entries from the earliest posting through today. Apply changes the
period and All dates resets it. Use Preview PDF, Download PDF or Download Excel for the entire
displayed period. Exports recheck permissions and statement contents. Refresh if the ledger changed.

## Reports

Recovery Summary shows each permitted active, settled or on-hold account once. Outstanding and open
promises are current positive balances, and missed follow-ups count overdue active accounts. Dates filter
submitted receipts and follow-up activity. Receipts are attributed to customers under their current officer,
including payments unrelated to promises. Follow-up counts and new promises use the actual author.
A dash for receipts or promises means the relevant data is unavailable. Totals reflect readable records only.

## Settings

When the receivable account is blank, Recovery uses the selected company's Default
Receivable Account. Opening settings fills the field. Save to persist the choice.
An explicit account takes precedence. Changing company clears the old selection.
Use an enabled, non-group Receivable account in that company's currency.

Use Company Settings for the receivable account, thresholds, intervals, default officer, exclusions,
reminders, ToDos and optional matching. Use Officer Assignments for individual or bulk reassignment.
The Users shortcut opens the native User list for authorized administrators. Company-specific access,
assignment rules and role permissions apply throughout.
