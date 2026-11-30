import frappe


def has_app_permission():

    user = frappe.session.user

    if not user or user == "Guest":
        return False

    if user == "Administrator":
        return True

    roles = set(frappe.get_roles(user))

    if not roles.intersection({
        "System Manager",
        "Accounts Manager",
    }):
        return False

    return bool(
        frappe.has_permission(
            "Customer Recovery Account",
            "read"
        )
    )
