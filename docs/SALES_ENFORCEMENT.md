# Optional Sales Enforcement — Phase 9 released

This feature is released with the verification bounds below. Production activation
is an owner decision. No production policy is created by installation or migration.
Native ERPNext credit checks and sales controllers continue to execute normally.

## Configuration and conditions

Create one **Recovery Sales Policy** for a registered recovery company with an
enabled recovery administrator and native company access. New Sales Order,
Delivery Note and Sales Invoice modes all default to **OFF**. Each document type
can independently use Warning or Block for submission and validated updates after
submission. Policy identity cannot be changed or deleted; disable every mode to
stop enforcement. There is no implicit default-company policy fallback.

Conditions are independently OFF initially. Hold uses the latest approved
hold/release. Approved limit uses the latest approved permanent facility plus the
single active temporary facility linked to that exact approval; expiry is checked
on the server date. Missing approved limit is unknown, with a separate condition
to require one. A native customer/group/company ERPNext limit remains independent
and is never rewritten or bypassed by a recovery exception.

Overdue invoices sum positive outstanding balances of submitted non-return Sales
Invoices with due date strictly before server today minus configured days, in
company currency. Broken promises sum positive remaining amounts with promised
date before today, excluding Cancelled/Superseded/Completed. These are current
stored balances, not a reconstruction of prior promises or future payment
allocations. Risk uses the highest Open register severity, inclusive of the chosen
Review/Warning/High/Critical threshold. A register condition reflects current
stored detection, not a newly executed risk scheduler. Monetary threshold
conditions use strictly greater than the configured amount.

## Financial basis and transaction boundary

Before native submission/update, a Customer lock serializes cooperating recovery
sales submissions and credit decisions. After the native controller updates sales
links, billing and GL, enforcement reads current locking sources within the same
transaction. Exposure is the installed native GL net customer balance plus open
unbilled Sales Orders and standalone unbilled Delivery Note portions. An order's
linked delivery adds no second order exposure; native billing replaces delivery
or order portions with GL. Advances/credits remain part of the native net basis.
Sources are bounded to 10,000 rows each and overflow fails closed.

The native helper's mixed-currency standalone delivery/item-billing ratio is not
certified. Enforcement explicitly rejects foreign-currency standalone delivery
or billing combinations requiring that ratio. Company/base-currency GL and order
sources remain supported. No FX consolidation is implemented.

Block raises after native processing so the transaction owner must roll back the
whole sales operation. Standard Frappe HTTP/RQ owners do so. Application code must
never catch the rejection and commit a partially submitted document. This module
never commits the sales transaction, writes GL, edits ERP source records or changes
owner settings. An unknown source/currency/configuration error can reject an
active Warning policy too; Warning does not certify an incomplete calculation.

Cancellation and native nonpositive credit-note/return submissions do not invoke
blocking. Native validation still governs whether they are valid reductions.
Amended documents have their own identity and do not inherit an exception.
Privileged raw SQL, arbitrary database setters, or other applications that commit
midway through document hooks remain outside this boundary and need separate
operational controls. Native order/delivery reopen, update-items and workflow submissions are tested. CSV import
parsing and native row insert/submit are tested with caller-owned rollback; this
does not certify every import batch/provider or custom workflow. Native bulk HTTP submission failure/whole rollback and expanded native browser
request/reviewer/Workspace/history/mobile pass. Universal bypass coverage is not
claimed.

## Document exceptions

A native-authorized writer can request a saved draft exception from its Recovery
menu. Supply a justification, positive maximum **total company exposure**, and an
expiry within 30 days. A different enabled recovery credit approver must review
it. Approval is bound to company/customer, document identity, canonical amounts,
items/references/taxes, exact policy hash, maximum exposure and inclusive expiry.
Current reviewer capability/company/customer access is checked at use. Changed
amounts/references/policy, expired approval, revocation, or excessive total exposure
require a new request. An exception is consumed only by one successful submission
in the same transaction; rollback restores it. It cannot waive native ERPNext
credit checks or unsupported financial/currency validation. Audit rows and
exceptions cannot be shared, edited or deleted through native CRUD/db_set.

## Audit and monitoring

ALLOW/WARN/EXCEPTION decisions commit with the sales transaction. BLOCK evidence
is registered on Frappe's full after_rollback callback and inserted through a
separate same-site connection that writes only an immutable Recovery Sales Decision.
It never swaps or commits the business connection. Savepoint rollback does not
trigger it. A database outage keeps sanitized application fallback/error logs;
monitor `SALES_BLOCKED` and `SALES_REJECTION_AUDIT_FAILED`, and reconcile failed
audit writes operationally. DB audit availability during an outage is not claimed.
Unknown approved limits use `has_approved_limit=0`, distinct from a real zero.

Native audit access requires current recovery audit capability, native company,
customer and source-document access, including export/share restrictions. A draft
rolled back with its initial insertion may have no surviving source; only full
company audit readers with native customer/type rights may inspect that immutable
denial. Native lists cap history authorization at1,000 candidate rows. The separate
filtered history API/native Recovery Sales Decisions report bounds31calendar days
and2,000 source facts, then applies current source authorization and pagination.
Refine filters on overflow; rows are attempts, never additive sales/cash totals.

`get_document_state` returns mode and the actor's own request status only, with no
hidden financial totals or private reviewer reasons. `monitor_document` requires
management/audit and complete native source/field rights. It returns the **current
stored position** from the same consistent request snapshot used by native source
authorization; a saved draft is not added and no submission is simulated. New
committed sources become visible and authorized in a subsequent request. This
read-only monitor does not acquire sales Customer/source update locks. Actual
submission continues to use current locking reads.

## Verification status

See DEVELOPMENT_STATUS for exact current gates. Python135/Node33, native18,
HTTP7 and four independent-session cases, dedicated actual forked RQ and native Chromium
request/approval flows pass. Native history251/page50 runs in0.044s. The history2,001-row overflow fails closed.
Independent races cover exactly one permitted native order, monitor snapshot
consistency, current-draft exception hashes after transaction-owner retry, and one
exception consumption/decision for concurrent submissions of the same draft. All31 recovery
models reject native Data Import for Administrator and manager (62combinations).
Six final supported migrations across three private namespaces preserve full
settings, accounting/sales parent-child contents and history; all reports/Workspace
shortcuts, currency metadata and indexes pass. Genuinely fresh Phase9 install passes
with zero policies/accounts/configs/financial records, six reports, visible sales
shortcuts, three protected models/indexes and OFF defaults. The final ordered
29-module gate passes prior-phase and sales native/security/race/HTTP/RQ/browser/
import/migration coverage. Source/security/performance and confidentiality reviews
pass within these documented bounds. Source synchronization and selected production
backup/deployment/preservation/worker/assets gates pass. Native live draft saves,
GL temporary-name finalization and scheduler timestamps are independently attributed
in private evidence; no submitted financial value was changed by this release.
Production has no sales policy or activation. Phase10 verification follows.
