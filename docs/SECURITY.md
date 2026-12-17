> Historical engineering notes from the previous release. See the README for the current feature set.

# Security and permissions

Private early native submit-permission candidate PASS: prepend only
self.check_permission("submit") before post_write_off_settlements; the remaining
native helper body AST is exact. Eight refused calls preserve all 1120 groups
and callback counts, including the other-company operator. Own-company native Loan
Manager/Accounts User still posts/cancels the independent 11052.36 write-off;
36 chart/12 GL checks, outer rollback/general queues/source hashes exact,1446
callbacks discarded, process 0. Native method restored; no source adoption.
This proposal does not clear the original native failure, actual RQ lifecycle,
HTTP/all-role scope, accounting rounding/moratorium failures or production release.

Caller-owned native savepoint containment PASS for eight refused settlement
helper calls: EACH restores all 1120 database/configuration groups and full Loan
state. The other-company post helper still inserts one draft before PermissionError;
its after-commit callback count increases by one and remains after savepoint
rollback. Callbacks are never executed; outer full rollback discards them. 36 chart/
12 GL checks and final full rollback/queues/source restoration PASS, process 0.
This is database-only caller recovery; native helper atomicity remains OPEN.

Static exact-source review reads 6925 Python files and finds four literal helper
references: normal-mode deferred enqueue and test-mode direct invocation for both
helpers. Native enqueue captures user; async worker restores it. Ordinary uncaught
worker exception rolls back before error logging/monitoring and error-log commit,
then re-raises; success commits. Finally hooks/callbacks remain a separate scope.
Five reviewed native source hashes are exact. No worker execution or HTTP clearance.
Initial AST review selected a class execute_job with the same name and failed
before any DB connection; retained. Corrected module-level selector passes.

Native direct settlement helper authorization PASS for an own-company Loan
Manager/Accounts User without System Manager. Reporter, recovery auditor and Guest
receive PermissionError on both helpers, with exact counts/full Loan state; all
1120 groups/queues/native sources restore. Other-company operator creation gate
FAILS: post-write-off helper raises PermissionError after inserting one draft
11052.36 Loan Write Off (docstatus 0). No GL or Loan change; entire rollback/queues
exact. Failure and diagnostic remain immutable. Methods have no whitelist decorator;
native run_doc_method checks whitelisting. No HTTP exploit/exposure or posted
accounting is claimed. Caught-error per-call atomicity remains an OPEN gate.

Separate native cancellation company gate PASS: an other-company Loan Manager/
Accounts User receives PermissionError before counts or Loan state change, while
the own-company operator cancels the valid write-off. Seven refused helper calls
and two authorized calls,36 chart/12 GL checks, all 1120 groups/queues/native
sources exact. This separate gate does not invoke or clear the failed
other-company post-write-off creation path. No RQ/HTTP/every-role clearance.

New native split-accrual rounding gate OPEN: a December 7 first installment demands
118.36, while native November 7–30 and December 1–6 monthly accruals are 94.68 and
23.67, total 118.35. An independent Decimal oracle confirms each segment and the
whole 30-day schedule; difference 0.01. Failure restores all 1120 groups/general
queues and occurs before settlement helper execution. Uses the PRIVATE selector;
no financial rounding correction or original native clearance is adopted.


Native Partial Settlement isolated PASS: supported Interest/Principal offset on a
NEW rollback-only product allocates 100 to interest, then 966 to 18.36 interest and
947.64 principal. Exact demand balances and both cancellation steps pass, with
36 chart/12 GL checks and all 1120 database/configuration groups/general queues/
native sources restored. No waiver or write-off documents. Uses the PRIVATE
unadopted selector; does not clear original native accrual failures or full async
settlement. Both earlier native fixture validation failures remain retained with
exact rollback. No production or installed-source changes.

Separate native direct-helper gate PASS on explicit synthetic December 6 dates:
post_write_off_settlements creates exactly one 11052.36 remaining-principal write-off
(12000 minus 947.64 paid principal), with balanced expense/principal GL. Native
cancel_linked_repayments_and_write_off cancels it and reverses GL; written-off
amount returns to zero. 36 chart/12 GL checks, all 1120 groups/general queues/native
sources/original selector exact; in_test/in_import false. Helpers are called
DIRECTLY in the owned rollback transaction. Registered callbacks are discarded;
no RQ worker or callback executes. This does not clear the December 7 rounding
failure, async settlement, all roles or production release.

Full Settlement callback boundary also PASS: 36 chart/10 GL checks, native
Settled/Disbursed transitions, expected submit/cancel callbacks REGISTERED ONLY,
no write-off/waiver execution,1120 groups/queues/native sources restored exactly.
The initial stale disbursement cleanup failure remains retained; native reload
before cancellation fixes the harness. Static AST review hashes six repayment
methods and confirms deferred execution remains a separate accounting gate.

Phase 10 moratorium/Line-of-Credit verification remains isolated and rollback-only.
Native capitalization and Add-to-first contractual schedules match independent
Decimal oracles, but native first-payment demand/accrual reconciliation fails for
both treatments. All failure database/configuration hashes and queue IDs restore
exactly; the failures remain release gates. No proposed interest-recognition or
capitalization correction is adopted. Simultaneously active Line-of-Credit schedule
selection, per-tranche interest/repeat behavior, native limit utilization and
synchronous GL reversal pass with 1120 preservation groups exact. Existing settings,
permissions and native/shared source files are unchanged. Commit/sendmail/RQ
execution are denied; registered after-commit callbacks are discarded. These
bounded passes confer no all-role, settlement, installed-app or production clearance.
Native Loan Manager/Accounts User operator scope also PASS: one NEW native user
with own-company User Permission, no System Manager, creates/repeats both 1.97
accruals; two other-company process attempts raise native PermissionError with
unchanged process/accrual/GL counts. Same 36 chart/eight GL checks/1120 groups exact,
1409 callbacks discarded and process 0. User/grants are rolled back; no
permission mocks or HTTP/every-role/full installed-app security clearance.

Application roles: Payment Recovery User, Officer, Supervisor, Manager, Auditor and Administrator (each prefixed `Payment Recovery`). Capabilities are checked in `security/policies.py` in addition to native Frappe read permissions and company/customer scope.

| Capability | Dedicated roles |
|---|---|
| Assigned customer visibility | All six |
| Company-wide visibility | Supervisor, Manager, Auditor, Administrator |
| Record follow-up / manual WhatsApp | User, Officer, Supervisor, Manager, Administrator |
| Create commitment | Officer, Supervisor, Manager, Administrator |
| Assign and refresh | Supervisor, Manager, Administrator |
| Approve credit | Manager, Administrator |
| Audit | Manager, Auditor, Administrator |
| Manage settings/automation | Administrator |

Administrator and System Manager have broad capability access. Accounts Manager has limited legacy capabilities, not automatic approval or automation authority. A capability alone does not imply access to every underlying DocType. Controlled rescheduling is available through the maker-checker lifecycle workflow.

Ledger/aging verify source scope and access; hidden financial rows can block a complete statement rather than silently report an incomplete balance. Internal reconciliation helpers are not public RPCs. Exports recheck source access and fingerprint; HTML escapes values and XLSX writes strings as strings. Browser requests remain authenticated.

Operational money calculations also require the documented two-decimal native
precision and company-currency account binding. This compatibility check does not
grant access or replace source permissions. Unsupported precision fails before
calculations; history and authorized settings remain available for review. See
[limitations](LIMITATIONS.md) and the separate [dependency review](DEPENDENCY_REVIEW.md).

Customer-filtered operational reports narrow their account permission scan to that
customer within an explicit read-only execution. Native account and source checks
still run. Nested customer scopes cannot switch to another customer, and identity
memos are isolated/restored on return or failure. Mutation services do not enter
this context; new report executions recheck assignments and user enablement.

Frappe's initial wizard assigns its new named administrator every installed role.
During Administrator's trusted initial setup only, the User validator removes the
dedicated Master Reader role from that new unprofiled owner when System Manager
and all recovery roles are present. Setup must still be incomplete. It does not
rewrite existing users or grant a role. Normal mixed-reader assignments, profiles,
later setup, other actors and client-supplied document flags retain their denial.

Use HTTPS, least privilege, regular backups and restricted administrator access. Do not publish production identifiers, statements, logs or secrets. Targeted pattern scans are not comprehensive security audits. Review existing repository metadata for contact information before public distribution. Report security issues privately to the repository maintainer, not with customer records in public issues.

<!-- PHASE4_V2_DOCUMENTATION -->
## Phase 4 V2 financial and document security

Financial operations enforce authorized actor, company, customer
and recovery-account scope.

Advanced financial records are controlled through application services.
Direct financial mutation and document deletion are restricted.

Controlled lifecycle decisions require independent maker-checker review.
Agreement configuration uses immutable snapshots and fingerprints.

The dedicated Payment Recovery Master Reader role provides restricted master
access. Explicit Company and Customer user permissions are required
for the scoped-reader path. Do not assign incompatible broad roles.

The installation hook establishes required master permissions without
automatically assigning users to the dedicated reader role.

Document-sharing protections restrict sharing of protected recovery
documents and prevent master sharing from bypassing scoped access.

Custom master permissions must be reviewed after framework upgrades,
particularly when upstream standard permissions change.

Financial writes acquire recovery-account locks and validate current
financial state before changing reservations or allocations.

Shared ledger locks may contend with accounting posting. Monitor
lock waits and avoid unnecessary long-running transactions.

Native/document and authenticated HTTP checks have recorded isolated evidence.
Phase10 adds independent financial allocation races; exact coverage is recorded
in DEVELOPMENT_STATUS.md rather than inferred from role definitions.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Shared workspace security

Frontend consolidation does not grant additional business
permissions. Server-side validation and authorization remain
mandatory for every financial operation.

Customer contact lookup must respect field-level permissions.
Customer-scoped panels must not be treated as a substitute for
backend authorization.

Restricted-user HTTP and named-user browser checks are recorded in
DEVELOPMENT_STATUS.md. Comprehensive advanced-dialog/theme/device combinations
remain broader than the tested scope.

<!-- PHASE5_HARDENING -->
## Phase 5 security hardening

Forecast management requires manage_settings plus company/customer scope and native permissions. Snapshot generation/history require full company recovery scope. Direct sharing is prohibited; legacy shares must not grant scoped access. Assignment and retention evidence are service-created and append-only. Frappe v16 controller hooks require truthy allowance to continue native role checks; None denies in the inspected runtime. Superuser and raw database writes remain privileged trust boundaries. Restricted HTTP/share/export verification is a release gate; see [status](DEVELOPMENT_STATUS.md).

## Phase 6 communication boundaries (released)

Communication configuration requires scoped settings capability. Message/consent/
audit/escalation records are service-owned and deny native writes, deletion,
sharing and unrestricted export. Legacy communication shares fail closed. Native
Contact read/select for the dedicated Master Reader requires at least one current
recovery Customer link and every party relationship within scope; mixed parties,
no-customer contacts and legacy Contact shares are denied. Existing standard
permissions are preserved when the narrow custom role is added.

Template edits invalidate approval and stamp the latest content author; that
author cannot approve the edit. Contact data stays encrypted, with only masks and
hashes in logs. Signed callbacks authenticate exact bytes before interpretation,
validate message/company/reference/state and atomically persist unique nonce/body
evidence. No arbitrary provider import or URL is configurable. Unknown acceptance
never causes automatic resend. Raw SQL/framework administrators remain a superuser
boundary. See [communication guide](COMMUNICATIONS.md).

## Analytics (Phase 7)

Each native report requires Customer Recovery Account report permission, current
company/customer scope and native source read rights. Receipt, agreement, promise,
risk, communication and approval availability never grants missing financial access.
Target/snapshot management permissions remain unchanged; full immutable company
snapshots cannot be filtered into customer/officer access. Report reference DocType
export denials remain in force. No cache/prepared result may grant stale access.

Read-only report executions memoize allowed account identities only within one
context. Native document checks still run; the context resets on failure/success.
Mutation services do not opt in. Synthetic tests verify assignment and enabled-user
revocation between executions, restricted HTTP/native report access, Guest denial,
partial scope and export denials. Message/provider/contact bodies and private credit/
review reasons are excluded from analytical rows. Recorded release checks pass;
see [Development status](DEVELOPMENT_STATUS.md) for actual verified boundaries.

Current credit positions additionally compare bounded trusted source identities to
natively readable identities before invoking the existing ERPNext exposure helper.
Hidden ledger/order/delivery/approval sources fail closed; contributing accounting
vouchers and linked billing invoices need native reads. Reasons never leave the
adapter. Scope-context cleanup is tested on nested reads and exceptions.

## Phase 8 configuration security

`Recovery Company Settings` requires `manage_settings`, standard native permissions
and Company read without shares. Only System Manager and Payment Recovery
Administrator have native create/read/write roles; no export/share/delete grant.
Native list/direct/create/save are tested with restricted company users, revocation,
disabled users, Guest and synthesized legacy shares. Before-validation checks and
a db_set guard protect configuration writes; direct SQL/framework superuser access
remains an administrative boundary. Additional-company identity cannot change and
records cannot be deleted through the model. The default company can only be edited
through its original Single, with no competing editable copy.

Company contexts restrict identity; they do not grant customer/account/source access.
The selector endpoint returns only authorized company/currency identities and hides
an unauthorized default. Operational multi-company scopes have the isolated native/
API/HTTP/browser coverage described in TESTING.md; this does not certify arbitrary
privileged scripts or all possible native-source combinations.
Native account/credit/forecast/communication read hooks now constrain registered,
natively permitted companies and active company context. Child/allocation/message
reads verify account-company-customer bindings; legacy recovery/credit shares fail
closed without deletion. Forecast endpoints authorize their explicit company and
preserve method/capability/source restrictions. Analytics filters scope the entire
read execution. Identity/share memoization is local to read-only report/forecast API calls, includes
company/user and is discarded on exit/error; mutations remain fresh.

The development Single settings permission/controller now requires native scope for
both its persisted default company and any proposed company. Additional-only managers
cannot read the default Single or forge a rebind using ignore_permissions. Existing
native roles still apply, and pre-schema validation has no new-table dependency.
Legacy Single shares fail closed. Internal settings selection remains distinct from
native/API authorization; it is not an alternate whitelisted settings endpoint.

Company job enumeration is internal and requires Administrator scheduler identity;
this does not elevate configured named installment/matching users. Durable source
bindings and native account/company/customer permissions remain mandatory. Error
logs contain method/company/error type, avoiding private exception body text.
Forecast Center holds company state per controller, invalidates old responses and
confirmations, and stops snapshot conflict replay after company changes. Consolidated
reports authorize every selected company and each native financial source, require
management portfolio capability and preserve native export denial. Full Phase8
deployment verification passes. All28 standalone recovery models disallow
Data Import; the installed native controller denies all56 Administrator/named-manager
model combinations before file parsing or row commits. Company selectors are
metadata-only and never grant access. Cached figures clear before reauthorization;
retained dialogs cannot submit against a replaced company/customer/page. Native
account company/customer/key changes are denied even through ignore_validate or
db_set; database uniqueness closes arbitrary-key concurrent creation races.

Desk sidebar permission probes now receive False for an unauthorized default Single,
while controller saves and legacy-share denials still raise. This prevents a native
SessionBootFailed crash without granting default settings access. The standard
Settings sidebar now opens Recovery Configuration: a single permitted company
redirects to its authoritative form; multiple companies use the constrained picker.
Custom sidebar layers remain owner-managed. Native/API/legacy-share gates stay active.

## Phase 9 security released

Sales policy management requires recovery settings capability and native company
scope. Internal decisions read complete current company/customer sources without
returning them to ordinary sales writers. Monitoring additionally requires complete
native source and field visibility. Evidence/native lists enforce current company,
customer, source, export and legacy-share restrictions. Exceptions require a saved
draft, separate current enabled approver, policy/document hashes, expiry and bounded
exposure. New evidence/configuration models disallow Data Import and sharing;
privileged raw SQL remains outside application controls. See SALES_ENFORCEMENT.

## Phase10 assessment health and dependency review (unreleased)

Aging health is service-owned operational evidence with native company/customer
scope, no user-editable states, no sharing/import/export and no copied financial
amounts or error bodies. Internal company-run rows are excluded from native reads.
Missing/review/failed/superseded health fails closed for current KPI/alert eligibility.
User scope checks remain independent of successful health.

The isolated `pip-audit` scan found84 advisory records in10 bench-managed Python
packages; duplicate advisory IDs occur. This is an open triage/remediation gate,
not a claim that every issue is exploitable through this app. The environment's
`pip check` passes. Frappe/ERPNext and local editable distributions are not certified
by a PyPI advisory scan. Several upstream pins exclude reported fixed releases;
no production dependency or framework upgrade was performed. Preserve supported
runtime compatibility and evaluate changes in isolation before approval/deployment.
The app's PDF path uses escaped fixed HTML, fixed options, disabled JavaScript and
local files, and the inspected Frappe wrapper suppresses HTML meta options. These
mitigations do not resolve unrelated framework parser/upload/authentication paths.

Native installed-app chart review found two separate scope boundaries: the shared
chart-name cache can return before consumer authorization, and Lending's pledged
securities consumer discards its company filter and uses unrestricted aggregates.
Private proposals recompute through consumers and replace that Lending path with
explicit company/native list/document permissions. Synthetic populated results
and restricted company denials pass; native sources remain unchanged. Native partial
price/assignment/release visibility is now reproduced as misleading totals in
the initial proposal. A later private candidate refuses non-company User
Permissions, owner-only source read and source permission hooks/query scripts
before data queries. It retains native list/document checks, validates saved
chart ACL/source even for previews, checks consumed field access/masks and caps
cumulative child rows. Company-only scoped native readers remain supported.
This conservative policy may refuse harmless restrictions; actual native
field/mask/owner negative checks now pass28paths, and populated
Administrator HTTP passes with per-request rollback and exact preservation.
V6 also passes32native permission-script metadata refusals before execution and
the actual5000child boundary/5001overflow checks; batched native reads reduce the
maximum probe from10014–10018to17–21SQL calls while retaining per-document checks.
Company-scoped nonAdmin populated HTTP now passes33checks including six actual
cross-company refusals. Native submitted no-loan collateral transitions pass36
checks with all database tables exact after rollback. Neither result certifies
Loan/disbursement/repayment workflows. Actual installed hook inventory finds no
hooks on the four Lending sources;16branch-integration checks use real policies
on additional candidate-only source declarations. They do not simulate native
Lending-hook activation or certify wildcard hooks. The retained private HTTP
identity/chart is additive, with every preexisting captured row preserved; no
production grant changes. These proposals remain uninstalled, and recovery
permission tests do not certify all installed-app chart endpoints.

Private v7 also bounds price loading through native permission-filtered lists
and retains every reconstructed Document read check. Actual5000prices pass exact
results and the original cost budget;5001prices refuse. The earlier v6price-query
budget miss remains retained. V7 repeats the native field/mask/owner, partial-scope,
role, submitted no-loan collateral and company-scoped HTTP checks successfully.
These private results do not resolve residual dependency advisories or authorize
production adoption.

The private loan-linked collateral continuation passes52 chart checks while native
secured demand loans progress through sanction, pledge, disbursement, partial
normal repayment, approved release and cancellation. Two companies use distinct
fresh applicants/products; original rows in all1119database tables plus site
configuration match after rollback. Six native after-commit job registrations
remain unexecuted;129callbacks are discarded and general queue IDs stay exact.
Native test/import flags remain false; permissions and validation stay active.
The initial duplicate product-name fixture failure is retained with exact rollback.
Loan accounting stays at its existing OFF state, so GL posting, interest-bearing/
term loans, deferred job execution and complete lifecycle coverage remain open.
No production setting change, source adoption or final-release clearance follows.

A separate accounting-enabled private gate passes28chart checks and four native
GL posting/reversal checks. ONE NEW transactional company enables loan accounting
and synchronous reversals; existing company settings remain exact. Native100-unit
disbursement and20-unit partial principal repayment balance per voucher/account;
native cancellation adds opposite entries and returns both balances to zero.
Collateral approval/cancellation and four restricted cross-company chart refusals
also pass. All1119tables plus site configuration restore exactly after rollback,
with general queue IDs unchanged and native test/import flags false. Commits,
messages and actual queue writes are denied; native deferred callbacks are
registered but discarded. No interest-bearing/term/multicurrency, async-reversal,
executed deferred-job, HTTP or full installed-app clearance is inferred.

Separate interest-bearing term-loan evidence verifies a12installment native
schedule against an independent Decimal oracle, disbursement/reversal GL entries
and28chart checks, including four restricted-company refusals. All1119tables plus
configuration restore exactly; accounting is enabled only for one new transient
company. Existing grants/settings stay exact; native validation stays active.
This narrows term schedule coverage only: posted accruals/term repayments, async
reversals, multicurrency, deferred execution and full installed-app security remain
separate gates. The initial oracle failure remains retained with exact rollback.

A further native daily-accrual gate passes36chart checks and six GL checks. A new
transient company uses Daily accrual/Actual365 and separate accrued-interest and
income accounts. A loan booked yesterday generates two exact daily accruals;
a repeated native single-loan process adds none. Native cancellations produce
balanced opposite entries. All1119tables plus configuration restore exactly,
with general queues unchanged and callbacks discarded. This is bounded synchronous
accrual evidence; no term repayment or full installed-app clearance is inferred.
Same-day schedule selection remains open: date-only and second-precision midnight
cutoffs exclude the row, but microsecond midnight/end-of-day select it. Native SQL
uses IFNULL(posting_date) with a bound comparison. No native source is modified;
empty-accrual and diagnostic harness failures are retained with their exact scope.

First-EMI automatic demand/accrual reconciliation remains an OPEN gate: the native
first interest demand is118.36 while its month-end accrual is98.63;19.73 is absent.
Both strict failed runs preserve all1120groups and general queues exactly. A
separate explicit native accrual process completes that gap before repayment in
another bounded probe:36chart checks/ten GL checks pass, including exact first-EMI
principal947.64, interest118.36, full payment1066 and synchronous reversals. All
1119tables plus configuration restore exactly. This is a manual-catch-up lifecycle
proof, not a PASS for the original automatic path or later installments/settlement.

An unadopted PRIVATE two-line selector proposal passes sequential daily and monthly
checks:36chart/four GL checks for same-day accrual/repeat/future-schedule exclusion,
and36chart/ten GL checks for first-EMI accrual/demand/repeat/payment/reversal without
explicit catch-up. It uses a calendar-day upper bound on schedule posting and
includes the next payment date whose native accrued-interest boundary is the
current cutoff. Native financial calculations/permissions remain unchanged. Both
restore all1120groups and general queues exactly; the native selector is restored
and installed source hashes stay exact. No installed source is patched. Original
native failures remain open; this does not certify all dates, leap years, multiple
schedules, freezes, moratoria, settlement, async jobs or production adoption.


### Private accrual freeze company-boundary review

The unchanged native Loan freeze hook, with the private accrual selector, fails
on a synthetic company different from the user's default: it cancels the 3.95 daily
accrual, then its new accrual process inherits the default company and selects no
loan. Four retained failures/diagnostics restore all 1120database/configuration
groups and native general queues exactly. Native call/return/query observation
confirms the selector is never reached; defaults and permissions are unchanged.

A separate unadopted two-line hook proposal passes company=self.company on
freeze/unfreeze. Together with the earlier selector proposal, the same-day gate
passes 44 chart/six native GL checks, cancellation/recreation, frozen next-day
cutoff, unfreeze/repeat and two native freeze logs. All1120groups/queues restore
exactly;1389after-commit callbacks are discarded. The original hook/selector and
native source hashes restore exactly. No installed source changes or native
failure clearance is claimed. Separate later-day unfreeze catch-up PASS 44 chart/
eight GL checks verifies an additional 3.95 accrual and repeat/no-duplicate with
all 1120groups/queues/functions/sources exact; 1402 callbacks discarded. Its initial
fixture-cutoff error is retained with exact preservation. All new owners ended.

Native pure helper coverage passes 450 checks over 400 Gregorian years, Daily/Monthly
leap/month/year boundaries and explicit Actual365/Actual360/ActualActual daily
rates against Decimal. It opens no DB connection and does not prove persisted
selector/accounting behavior on those dates. Static inventory hashes 21 matching
sources among 338 native Lending Python files and records 130 named calls; eight of
ten non-test accrual-process calls omit an explicit company keyword. That static
observation does not establish runtime defects in the other callers. Full native
consumer authorization, multiple schedules, moratoria and settlement remain open.

### Private persisted calendar and moratorium boundaries

A new submitted native leap-year schedule passes408exact selector comparisons
against an independent date oracle: original native and unadopted PRIVATE selector,
Daily/Monthly cutoffs before/on/after installments and maturity, with and without
specific-disbursement filtering. 28chart/two GL checks pass; all1120database and
configuration groups/general queues restore exactly,1344callbacks discarded.
The original same-day exclusion is characterized and remains unresolved.

Separate native Actual/Actual accruals for Feb28/29/Mar1 2024 each equal3.93,
matching independent Decimal/366 and totaling11.79. Repeats create no duplicates;
all three cancellations produce exact balanced native reversals. 28chart/eight GL
checks pass, all1120groups/queues restore,1394callbacks discarded. A native fiscal
year is added only inside the rollback transaction because historical coverage
was absent. Existing settings and installed sources stay unchanged. This uses the
PRIVATE selector and cannot clear the original native selector failure.

Native two-month EMI and Principal moratorium schedules each pass472selector
comparisons,28chart/two GL checks and exact1120group/queue rollback. Each has14
monthly rows, zero principal through the specified moratorium end and total12000
principal. EMI rows have zero payment/interest during that interval; Principal rows
retain interest-only payment. The oracle distinguishes native EMI accrual-start
and ordinary Principal start, including leap/installment/maturity boundaries.
1344callbacks per process are discarded. This proves schedule/selector behavior,
not moratorium accrual posting, capitalization, repayment or full lifecycle.

All four owned processes exit0 and restore the original selector/source hashes.
No proposal adoption, production change, complete native-app security clearance or
Phase10 release is implied. Multiple disbursements/active schedules, settlement,
asynchronous jobs and the previously recorded release gates remain separate.

A separate sequential two-disbursement lifecycle passes40chart/six GL checks:
two6000native disbursements create an Outdated first schedule and Active second
schedule with12000principal. Private selection includes only the active schedule,
refuses selection through the old disbursement filter, and explicit native daily
accrual/repeat/reversal passes. Cancelling the second disbursement reactivates the
first schedule; cancelling both restores zero principal through native reversals.
All1120groups/general queues and native selector/source restore exactly;
1392callbacks discarded. Initial missing-Decimal-constant harness failure remains
retained with exact rollback. The corrected process exits0. This does not validate
the implicit disbursement accrual process's company forwarding, simultaneously
active/Line-of-Credit schedules, moratorium accounting or settlement.

### Private moratorium accounting and disbursement company gates

New Principal and EMI moratorium accounting probes use the existing unadopted
PRIVATE selector in owned memory, native financial/permission functions, actual
submissions and synchronous reversals. Principal accrues 3.93 on Feb28/29/Mar1 2024
against independent Decimal 12000×12%/366. EMI produces no accrual or accrual GL on
four pre-end cutoffs, including leap day and the day before its May28 boundary;
from that boundary three daily 3.93 entries total 11.79. Every cutoff is repeated
without duplicates. Each passes 28 chart/eight GL checks; all 1120 database/configuration
groups and general queue IDs restore exactly. Original selector/source hashes
restore; 1394 Principal/1418 EMI callbacks are discarded. Both owner processes exit 0.
No commit, real send or job executes; existing settings remain unchanged. This
narrows daily posting/suppression only; capitalization and repayment remain open.

A separate native second-disbursement gate FAILS with exact 1120 group/queue rollback:
the automatically created accrual process inherits a different default company,
so the first 6000 tranche receives no interest instead of independent Decimal 1.97.
The PRIVATE selector is already active, distinguishing this failure from its
known original date-boundary defect. No user/company default or permission changes.
The original failure is retained. A separate PRIVATE one-keyword on_submit
proposal forwards company=self.company, preserving the exact native method body
otherwise. In owned process memory, combined with the private selector, it passes
40 chart/eight GL checks: implicit first-tranche accrual 1.97 and native reversal,
subsequent 12000-principal accrual 3.95/repeat/reversal and schedule cancellation/
reactivation. All 1120 groups/queues/original functions/source hashes restore exactly;
1402 callbacks discarded, process exit 0. Installed/shared source stays unchanged.

Separate native permission coverage passes six refusals: the existing scoped
reporter, recovery auditor and Guest each call the native process helper with and
without explicit company. Native create/submit raises PermissionError and actual
process/accrual/GL counts remain unchanged. No new grant or permission replacement;
the internal helper is not whitelisted. The same private correction lifecycle also
passes 40 chart/eight GL checks, all 1120 groups/queues/functions/sources restore,
1402 callbacks discarded, process exit 0. This narrows those existing restricted
actors only; it does not prove loan-operator roles, every native caller/HTTP route,
capitalization/repayment, full installed-app security or production adoption.
All new QA owners have ended. Phase10 remains 90%, NOT RELEASED.
