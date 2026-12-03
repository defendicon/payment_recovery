import frappe

RECOVERY_USER = "Payment Recovery User"
RECOVERY_OFFICER = "Payment Recovery Officer"
RECOVERY_SUPERVISOR = "Payment Recovery Supervisor"
RECOVERY_MANAGER = "Payment Recovery Manager"
RECOVERY_AUDITOR = "Payment Recovery Auditor"
RECOVERY_ADMIN = "Payment Recovery Administrator"

RECOVERY_ROLES = (
    RECOVERY_USER,
    RECOVERY_OFFICER,
    RECOVERY_SUPERVISOR,
    RECOVERY_MANAGER,
    RECOVERY_AUDITOR,
    RECOVERY_ADMIN,
)


MASTER_READER = "Payment Recovery Master Reader"


def ensure_roles():

    created = []
    existing = []

    for role in (*RECOVERY_ROLES, MASTER_READER):

        if frappe.db.exists("Role", role):
            existing.append(role)
            continue

        frappe.get_doc({
            "doctype": "Role",
            "role_name": role,
            "desk_access": 1,
            "disabled": 0,
        }).insert(ignore_permissions=True)

        created.append(role)

    return {
        "created": created,
        "existing": existing,
    }
