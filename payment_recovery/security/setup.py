import frappe

from payment_recovery.security.roles import (
    MASTER_READER,
    ensure_roles,
)


def ensure_master_permissions():

    from payment_recovery.security.sharing import (
        require_clean_sharing_state,
    )

    require_clean_sharing_state()


    ensure_roles()

    created = []
    existing = []

    for doctype in ("Company", "Customer", "Contact"):

        rows = frappe.get_all(
            "Custom DocPerm",
            filters={
                "parent": doctype,
                "role": MASTER_READER,
            },
            fields=[
                "name",
                "permlevel",
                "read",
                "select",
                "write",
                "create",
                "delete",
                "submit",
                "cancel",
                "amend",
                "report",
                "export",
                "import",
                "share",
                "print",
                "email",
                "if_owner",
            ],
        )

        if rows:

            if len(rows) != 1:

                frappe.throw(
                    "Duplicate Master Reader permission: "
                    + doctype
                )

            row = rows[0]

            prohibited = (
                "write",
                "create",
                "delete",
                "submit",
                "cancel",
                "amend",
                "report",
                "export",
                "import",
                "share",
                "print",
                "email",
                "if_owner",
            )

            if (
                row.permlevel != 0
                or not row.read
                or not row.select
                or any(row.get(field) for field in prohibited)
            ):

                frappe.throw(
                    "Unexpected existing Master Reader permission: "
                    + doctype
                )

            existing.append(doctype)

            continue

        # Custom permissions can replace standard permission rules
        # in Frappe. Preserve the complete effective permission matrix
        # before adding the dedicated role.

        current_custom = frappe.get_all(
            "Custom DocPerm",
            filters={"parent": doctype},
            pluck="name",
        )

        if not current_custom:

            standard = frappe.get_all(
                "DocPerm",
                filters={"parent": doctype},
                order_by="idx asc",
                fields=["*"],
            )

            custom_fields = {
                field.fieldname
                for field in frappe.get_meta(
                    "Custom DocPerm"
                ).fields
            }

            for original in standard:

                values = {
                    field: original.get(field)
                    for field in custom_fields
                    if field in original
                    and original.get(field) is not None
                }

                values.update({
                    "doctype": "Custom DocPerm",
                    "parent": doctype,
                    "parenttype": "DocType",
                    "parentfield": "permissions",
                    "idx": original.idx,
                })

                frappe.get_doc(values).insert(
                    ignore_permissions=True
                )

        permission = frappe.get_doc({
            "doctype": "Custom DocPerm",
            "parent": doctype,
            "parenttype": "DocType",
            "parentfield": "permissions",
            "role": MASTER_READER,
            "permlevel": 0,
            "read": 1,
            "select": 1,
            "write": 0,
            "create": 0,
            "delete": 0,
            "submit": 0,
            "cancel": 0,
            "amend": 0,
            "report": 0,
            "export": 0,
            "import": 0,
            "share": 0,
            "print": 0,
            "email": 0,
            "if_owner": 0,
        })

        permission.insert(
            ignore_permissions=True
        )

        created.append(doctype)

        frappe.clear_cache(doctype=doctype)

    return {
        "created": created,
        "existing": existing,
    }
