import frappe

from payment_recovery.security.roles import (
    RECOVERY_USER,
    RECOVERY_OFFICER,
    RECOVERY_SUPERVISOR,
    RECOVERY_MANAGER,
    RECOVERY_AUDITOR,
    RECOVERY_ADMIN,
    RECOVERY_ROLES,
)

LEGACY_ADMIN_ROLES = frozenset({
    "System Manager",
})

LEGACY_MANAGER_ROLES = frozenset({
    "Accounts Manager",
})

CAPABILITIES = {
    "view_dashboard": set(RECOVERY_ROLES),

    "view_assigned_customers": set(RECOVERY_ROLES),

    "view_company_customers": {
        RECOVERY_SUPERVISOR,
        RECOVERY_MANAGER,
        RECOVERY_AUDITOR,
        RECOVERY_ADMIN,
    },

    "record_followup": {
        RECOVERY_USER,
        RECOVERY_OFFICER,
        RECOVERY_SUPERVISOR,
        RECOVERY_MANAGER,
        RECOVERY_ADMIN,
    },

    "create_commitment": {
        RECOVERY_OFFICER,
        RECOVERY_SUPERVISOR,
        RECOVERY_MANAGER,
        RECOVERY_ADMIN,
    },

    "whatsapp_reminder": {
        RECOVERY_USER,
        RECOVERY_OFFICER,
        RECOVERY_SUPERVISOR,
        RECOVERY_MANAGER,
        RECOVERY_ADMIN,
    },

    "assign_customers": {
        RECOVERY_SUPERVISOR,
        RECOVERY_MANAGER,
        RECOVERY_ADMIN,
    },

    "refresh_balances": {
        RECOVERY_SUPERVISOR,
        RECOVERY_MANAGER,
        RECOVERY_ADMIN,
    },

    "reschedule_commitment": {
        RECOVERY_MANAGER,
        RECOVERY_ADMIN,
    },

    "approve_credit": {
        RECOVERY_MANAGER,
        RECOVERY_ADMIN,
    },

    "view_audit": {
        RECOVERY_MANAGER,
        RECOVERY_AUDITOR,
        RECOVERY_ADMIN,
    },

    "manage_settings": {
        RECOVERY_ADMIN,
    },

    "manage_automation": {
        RECOVERY_ADMIN,
    },
}

LEGACY_MANAGER_CAPABILITIES = {
    "view_dashboard",
    "view_assigned_customers",
    "view_company_customers",
    "record_followup",
    "create_commitment",
    "whatsapp_reminder",
    "view_audit",
}


def get_roles(user=None):

    user = user or frappe.session.user

    if not user or user == "Guest":
        return set()

    if not frappe.db.get_value(
        "User", user, "enabled"
    ):
        return set()

    return set(frappe.get_roles(user))


def can(capability, user=None):

    user = user or frappe.session.user

    if capability not in CAPABILITIES:
        return False

    if not user or user == "Guest":
        return False

    roles = get_roles(user)

    if not roles:
        return False

    if user == "Administrator":
        return True

    if roles.intersection(LEGACY_ADMIN_ROLES):
        return True

    if (
        roles.intersection(LEGACY_MANAGER_ROLES)
        and capability in LEGACY_MANAGER_CAPABILITIES
    ):
        return True

    return bool(
        roles.intersection(
            CAPABILITIES[capability]
        )
    )


def require(capability):

    if not can(capability):
        frappe.throw(
            "Payment Recovery: Access denied.",
            frappe.PermissionError,
        )


def can_access_company(company):

    from payment_recovery.configuration.context import current_company
    from payment_recovery.configuration.registry import default_company
    from payment_recovery.configuration.scope import permitted_companies

    # Business services without an explicit context preserve the legacy default.
    # Native list/document hooks may span all permitted configured companies.
    selected = current_company() or default_company()
    return bool(company and company == selected and company in permitted_companies())


def can_access_account(account):

    if isinstance(account, str):
        account = frappe.get_doc(
            "Customer Recovery Account",
            account,
        )

    if not can_access_company(account.company):
        return False

    if not frappe.has_permission(
        "Customer",
        "read",
        doc=account.customer,
     ignore_share_permissions=True):
        return False

    if can("view_company_customers"):
        return True

    return bool(
        account.assigned_user
        and account.assigned_user
            == frappe.session.user
    )


def require_account(account, capability):

    require(capability)

    if not can_access_account(account):

        frappe.throw(
            "Access to this recovery account is denied.",
            frappe.PermissionError,
        )
