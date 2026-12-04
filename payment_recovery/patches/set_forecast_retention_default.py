"""Persist the upgrade default only when no owner value has been stored."""

import frappe


def execute():
    doctype = "Payment Recovery Settings"
    field = "forecast_retention_days"
    # Read the raw Single row: Int casting would turn an empty string into zero.
    value = frappe.db.get_value(
        "Singles", {"doctype": doctype, "field": field}, "value",
        for_update=True, order_by="field"
    )
    if value is None or value == "":
        frappe.db.set_single_value(doctype, field, 365, update_modified=False)
