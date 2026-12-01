import frappe

from payment_recovery.security.policies import can


def has_app_permission():

    return bool(
        can("view_dashboard")
        and frappe.has_permission(
            "Customer Recovery Account", "read"
        )
    )
