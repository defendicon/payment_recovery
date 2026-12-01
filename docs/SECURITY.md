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
