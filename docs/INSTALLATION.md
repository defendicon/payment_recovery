# Installation and configuration

## Prerequisites
A working Frappe Bench with ERPNext v16, a configured site, database backups, working workers/Redis/scheduler, and administrator access. PDF rendering must work on the target installation; XLSX export uses openpyxl. Validate dependencies and versions on a disposable site first. Fresh installation and repeated supported migrations passed on the reference MariaDB stack; arbitrary legacy-version upgrades and other database engines remain unverified.

## Verified compatibility scope

| Environment | Versions | Evidence and remaining gate |
|---|---|---|
| Reference deployment | Frappe16.53.0, ERPNext16.52.1, Python3.14.10, MariaDB11.8 | Phases1–9 released; Phase10 full regression and final deployment remain separate gates. |
| Private supported-release candidate | Frappe16.63.1 at the reviewed upstream tag, copied ERPNext16.52.1, Python3.14.10 | Install/dependency checks,157 Python tests, core Desk assets, native fresh/owner setup,27 native/race/RQ modules,8 HTTP and3 browser modules pass. Native upload/image/PDF and an actual synthetic16.53.0->16.63.1 upgrade/repeat preserve financial/history/settings/roles. Runtime dependency remediation and selected production deployment remain open gates. |
| Private eleven-app candidate | Frappe16.63.1, ERPNext16.52.1, Insights3.51.0, copied additional installed apps | Native install/setup, recovery native/HTTP/browser gates, bounded analytics/imports, worker lifecycle and navigation configuration pass within the scope in [current status](DEVELOPMENT_STATUS.md). Original populated-upgrade failure, residual advisories and production authorization remain open. Private Node/cache-source proposals are separate from upstream release compatibility. |
| Other framework combinations or database engines | Unverified | Do not infer support from a matching major version or a successful package install. |

This matrix records verified scope, not permission to change the production
framework. Preserve the selected site's framework, accounting settings and feature
flags during routine app work. A framework upgrade needs its own reviewed scope,
current verified backup and compatibility/deployment procedure. Consult
[dependency review](DEPENDENCY_REVIEW.md) and [current status](DEVELOPMENT_STATUS.md)
before selecting a release; a clean Python audit does not clear Node dependencies.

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

<!-- PHASE4_V2_DOCUMENTATION -->
## Phase 4 V2 installation and upgrade

The reference deployment uses Frappe and ERPNext v16 with MariaDB.
The package currently declares Python 3.14 or newer.

Use a staging environment for first installation or upgrades.
Obtain a database and files backup before migration.

Example installation commands from the bench directory:

    bench get-app https://github.com/defendicon/payment_recovery
    bench --site your-site install-app payment_recovery
    bench --site your-site migrate
    bench build --app payment_recovery
    bench --site your-site clear-cache

For an existing installation, update the application source to the
intended revision before migration. Preserve the production database
and existing accounting transactions.

The after_install and after_migrate hooks ensure dedicated master
permissions and six financial lookup indexes. Index setup validates
required columns and rejects conflicting index definitions.

Inspect settings, roles, scheduler registrations and index definitions
after migration. Confirm legacy matching is disabled before activating
advanced commitment processing.

Enable advanced features individually only after authorization,
workflow verification and operational acceptance.

Phase 5 verified a fresh isolated MariaDB installation and four repeated
migrations, including all six existing financial indexes, forecast indexes,
retention defaults and cron registration. Full legacy-version upgrade
fixtures and other database engines remain unverified.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## UI consolidation deployment

The shared frontend assets are registered through application hooks:

- public/js/customer_selector.js
- public/js/simple_recovery.js
- public/js/workspace_panels.js
- public/css/recovery_design.css

Before deploying, back up the site. Run the standard site migration,
application asset build and cache clearance. Restart web services
using the deployment's process manager.

Existing Custom Sidebar records may override updated standard
navigation. Inspect and back up conflicting module-specific
customizations before resetting them.

Do not reset unrelated modules or users' customizations.

<!-- PHASE5_HARDENING -->
## Phase 5 upgrade gate

See [forecasting](FORECASTING.md) and [development status](DEVELOPMENT_STATUS.md). The upgrade adds Recovery Forecast Retention Event and a post-model-sync missing retention default patch. Review and verify a current backup before production migration. Test installation and repeated migration in isolation first; preserve all activation flags. A source update alone does not install the new schema.

## Phase 6 upgrade additions (released)

Phase 6 adds ten communication/escalation DocTypes, a communication Desk
page and navigation/form actions. Migration installs communication lookup indexes
and a gated 15-minute Cron registration. It also adds read/select-only Contact
permissions to the dedicated Master Reader, preserving the existing native/custom
permission matrix and enforcing every Contact party relationship in recovery scope.
There is no automatic policy creation or feature activation. All old recovery/
forecast settings and accounting records must remain unchanged.

Use the standard supported backup, selected-site migration, app build, cache clear
and graceful web/worker reload release procedure above. A cache clear does not
reload already-imported hook/service code. Verify disabled flags, permissions,
indexes, Cron, versioned assets and process health after deployment. Fresh isolated installation, four repeated upgrade migrations and selected-site
production migration passed; see DEVELOPMENT_STATUS.md for exact release evidence.

For a permissions upgrade, have the new scope hooks loaded in web processes before
new native read permissions become effective, or keep traffic paused through the
permission transition. Verify code/process freshness and native scope together.
Check intended public assets are readable by nginx (for example, 0644 for a new
public JavaScript file); a restrictive development umask can leave Python-served
QA working while nginx returns 403. Keep private artifacts restricted. Verify
served asset bytes rather than inferring success from build exit status.

RQ parents with supervisor autorestart=true can receive one warm TERM, finish
active jobs and restart naturally without a supervisor stop timeout. Record old
PIDs, send once, wait for fresh RUNNING PIDs and keep web available. Check the actual
process configuration before using this method; repeated signals can force exit.

## Phase 7 analytics upgrade

Four standard Script Reports and workspace shortcuts are introduced in source.
They use existing DocTypes and require native source permissions; migration does
not grant export or activate forecasting/communications. Use the supported selected
site migration/build/cache/worker procedure above only after the Phase 7 release
gates pass and a current production backup is verified. The selected reference
deployment has passed those gates; new deployments still require their own checks. Do not migrate all sites
or build through a QA assets symlink. Private upgrade checks preserve full raw
settings and accounting contents; fresh-install verification is recorded separately
in [Development status](DEVELOPMENT_STATUS.md). Source presence is not deployment.

## Phase 8 configuration upgrade — released

New schema `Recovery Company Settings` stores additional companies. The legacy
Single is directly registered as its existing company: no owner settings copy,
activation, account backfill or financial mutation occurs during migration. Native
Single validation stays compatible before the new table exists. Additional-company
accounts must be leaf Receivable in the company's currency; foreign-currency
receivable configuration remains unsupported. Cross-company currencies are separate.

The operational monetary contract requires effective native Currency precision of
two and compatible amount-field overrides. This uses Frappe's Currency Precision
setting or its selected native/per-currency number format. Unsupported precision
fails before recovery calculations and active sales policy facts. Native settings
and historical records remain available for review; no owner value is rewritten.
Keep affected automation/policies OFF and review compatibility rather than changing
accounting precision to bypass this boundary. See [limitations](LIMITATIONS.md)
and the pending [dependency release gate](DEPENDENCY_REVIEW.md).

Four supported private migrations across existing and fresh namespaces preserve all
raw Single rows and six accounting table contents. Final-source fresh installation and four supported isolated upgrades PASS.
Final production runtime/worker/assets and preservation gates PASS; current released
baseline is Phase9. Existing owner settings, accounting contents, keys/history and
activation states are preserved. Never run enabled production multi-company tests.
Runtime/API/UI/job changes are covered by the final tests in DEVELOPMENT_STATUS.
Phase9 selected deployment passes its own current verified backup, migration,
build/cache, graceful reload and read-only preservation/asset gates. No production
sales policy is created. Do not activate production sales enforcement.


Company-job migrations preserve existing frequencies but replace seven registered
method paths with `configuration.jobs.scheduled_*_cycle`; verify obsolete methods
are absent to avoid duplicate cycles. Four private supported migrations preserve
complete owner/company settings and six financial tables. A separate genuinely
fresh Phase8 namespace installs current company schema, five reports and seven
company jobs with no accounts/configurations/policies/financial transactions, OFF
forecast flags and default retention365. Its final check found and fixed an empty
registry returning SUCCESS instead of DISABLED. Final exact-source upgrade/build/
worker/assets/production verification subsequently passed for Phase8.

Phase8 identity upgrade preflight is read-only and stops before migration when
recovery accounts contain duplicate company/customer pairs or incomplete identities.
It reports aggregate counts without exposing customers. There is no automatic repair.
A successful isolated upgrade adds a composite unique constraint and preserves all
existing keys and assignment history. This DDL belongs only to installation/migration,
never to a request or financial transaction. Phase8 production preservation gates pass.

## Staged activation and incident handling

Reference compatibility is Frappe16.53.0 / ERPNext16.52.1 / Python3.14 / MariaDB.
The reference is tested, not a promise of compatibility with arbitrary patches,
legacy databases, PostgreSQL or custom sales controllers. Review framework-pinned
package advisories and staging results before changing the runtime.

Release never authorizes activation. An owner-approved rollout should proceed in
this order, validating one permitted company and named role set at each step:

1. Configure company/receivable identity, exclusions and native Company/Customer
   permissions. Verify direct/list/report/export denial outside scope.
2. Reconcile read-only recovery, credit, aging and ledger views to native ERPNext.
   Resolve discrepancies before enabling writes or automation.
3. Exercise manual commitments, purpose allocation and independent lifecycle
   approvals with authorized users. Keep legacy matching off when using advanced
   processing. Review reversal behavior before enabling recurring generation.
4. Enable company recovery/credit/recurrence jobs individually, with the intended
   named actor, bounded batches, queue monitoring and failure recovery.
5. Enable forecasts, targets and snapshots individually; verify date/currency/
   attribution definitions. Enable retention separately only after reviewing
   expiry/cutoff preview, backups and immutable audit preservation.
6. Enable internal communication/escalation separately. Live customer delivery
   requires a reviewed real adapter, credentials, consent/quiet hours and an
   approved activation test; the shipped mock is isolated-only.
7. Introduce sales policy Warning before Block after native workflow/import/RQ
   acceptance. Verify independent exceptions and a documented way to set modes
   OFF. Do not alter native ERPNext credit checks to bypass an app rejection.

On an incident, stop or disable the affected company feature through its normal
settings, preserve evidence and identify in-flight jobs before retrying. Unknown
provider acceptance must be reconciled rather than resent. Restore neither an old
production database nor accounting timestamps as routine rollback. Prefer a
reviewed forward fix; source rollback must remain compatible with installed schema.
Keep audit/settings/history records. Recheck flags, native permissions, process
freshness and served asset bytes after recovery. Never run enabled production QA.


Phase10 adds the service-owned Recovery Aging Health model and lookup fields. It
preserves owner configuration and does not backfill invented successful assessments.
Risk/KPI eligibility waits for a normally enabled verified cycle. Source loaded
before schema returns SCHEMA_NOT_READY instead of applying aging risks without
health storage. Follow the full selected-site migration/reload procedure; final
Phase10 production deployment has not yet occurred.

When evaluating a framework dependency update, solve EVERY installed app against
explicit trusted local Frappe/ERPNext/app sources. Reject a resolver report that
substitutes a similarly named PyPI package for the bench framework. Broad declared
framework ranges do not prove shared-library compatibility: the private full-stack
review found an SQLGlot pin conflict despite compatible Frappe major ranges. Use
[dependency review](DEPENDENCY_REVIEW.md) for the current unresolved release gate.

Full-stack native fresh installation and controller imports are verified privately,
but an analytics/framework upgrade has additional migration effects: legacy-v2
content can block it; newer Insights retires a site permission switch and published
content's permission-user columns, and transforms shares/visibility. Audit the
exact patches and preserve synthetic content/settings/roles before proposing a
production upgrade. Fresh installation alone does not validate those changes.

Run supported backups in a clean command/process and verify the exit code as well
as artifact contents. Private Python3.14/DuckDB1.4.5 checks found a fatal shutdown
after GC freezing in a mixed analytics/backup process. Keep the clean-process
backup boundary; any framework GC environment change needs its own reviewed
compatibility and worker checks. Existing production runtime settings stay as found.

For the eleven-app candidate, native migration exit0 is followed by a failing
independent preservation check. Keep that result separate from the passing
three-app upgrade and eleven-app same-version migrations. Before a selected
full-stack upgrade can be proposed:

1. Capture raw owner Singles, factory-user timezones/defaults, user/role-profile
   grants, all original custom-field/property-setter rows, and effective native
   field order for customized DocTypes. Retain exact source/config/backup hashes.
2. Review native value changes explicitly. The tested core patches change
   snapshot-report frequency from Daily to Weekly and clear factory
   Administrator/Guest timezones under their documented conditions. A native
   default change does not authorize replacing an existing owner's value.
3. Define a narrow supported settings-preservation procedure, with per-field
   preconditions, expected audit changes and independent after-verification.
   Do not restamp metadata, replace whole Singles tables or rewrite baselines
   to turn a failed check green. New fields require an explicit reviewed meaning.
4. Verify effective customization order as well as field definitions. Native
   metadata loads custom fields by `idx`; preserved `insert_after` values alone
   do not prove identical placement when insertion anchors are shared. A private
   replay under the candidate schema changes POS Profile/Sales Invoice ordering;
   original index ties limit reconstruction of the old effective order. No
   blanket timestamp/index exclusion clears this boundary.
5. Only after preservation is demonstrated, perform and independently verify a
   repeat migration, full application/runtime/dependency gates and a current
   supported backup. Production framework, Insights, Node and environment scope
   still requires its own concrete authorization; feature activation remains
   owner-controlled.

A separate private rehearsal now provides a concrete layout-preservation option:

1. On the old version, capture the actual native effective field sequence for
   every customized DocType, not just Custom Field idx/insert_after. Repeated
   native reads must agree; keep the original raw metadata/settings/defaults,
   grants, encrypted Auth and config immutable.
2. Where no owner field_order Property Setter exists, use the native Customize
   Form field_order mechanism to add that captured sequence. Validate through
   native Property Setter controllers and prove all original rows and effective
   layouts remain unchanged. Preserve existing owner setters. Do not rewrite
   custom-field indexes or audit timestamps.
3. Make and fully verify a current supported backup after that additive
   protection. Run the supported migration without skipping native patches or
   the legacy analytics blocker. Verify retained field order, original financial
   contents, settings, roles, Auth and config independently.
4. If native patches changed specific owner settings, use a narrowly recorded
   per-field operation only after exact current-value and metadata preconditions.
   The private rehearsal restores report frequency and two factory-user timezone
   fields/native defaults through supported APIs. It keeps native modification
   audits. Snapshot reports are OFF in this case; an enabled configuration needs
   a separate native cadence/scheduler check.
5. Review native standard-field retirements explicitly. The candidate removes
   User.list_sidebar from metadata while retaining its stored old User column,
   and replaces five Web Form layout/HTML fields. Retained fields remain ordered;
   this does not certify identical old UI behavior. Keep original failed checks.
6. Repeat the supported migration and independent checks before clearing that
   procedure. The original populated-upgrade evidence remains separate. Native
   Insights limit/permission/default transformations and new Flow scope also
   require the documented review and concrete production authorization.

The private rehearsal's first and repeat preservation checks pass 60 original
tables and 45 retained layouts under these explicit transformations.
No production framework/settings/environment change follows from this evidence.
