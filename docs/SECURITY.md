# Security and permissions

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

Administrator and System Manager have broad capability access. Accounts Manager has limited legacy capabilities, not automatic approval or automation authority. A capability alone does not imply access to every underlying DocType. Reschedule capability exists but a complete rescheduling workflow is not established.

Ledger/aging verify source scope and access; hidden financial rows can block a complete statement rather than silently report an incomplete balance. Internal reconciliation helpers are not public RPCs. Exports recheck source access and fingerprint; HTML escapes values and XLSX writes strings as strings. Browser requests remain authenticated.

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

Role and document-access checks were verified through Bench Console.
Independent authenticated HTTP tests and complete concurrent service
execution remain outstanding.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Shared workspace security

Frontend consolidation does not grant additional business
permissions. Server-side validation and authorization remain
mandatory for every financial operation.

Customer contact lookup must respect field-level permissions.
Customer-scoped panels must not be treated as a substitute for
backend authorization.

Restricted-user authenticated HTTP verification, comprehensive
field-permission regression and enabled advanced-dialog transaction
testing remain outstanding.

<!-- PHASE5_HARDENING -->
## Phase 5 security hardening

Forecast management requires manage_settings plus company/customer scope and native permissions. Snapshot generation/history require full company recovery scope. Direct sharing is prohibited; legacy shares must not grant scoped access. Assignment and retention evidence are service-created and append-only. Frappe v16 controller hooks require truthy allowance to continue native role checks; None denies in the inspected runtime. Superuser and raw database writes remain privileged trust boundaries. Restricted HTTP/share/export verification is a release gate; see [status](DEVELOPMENT_STATUS.md).
