"""Read-only upgrade checks before Frappe retires old module metadata."""
import frappe

from payment_recovery.followup import ACTIVE_STATUSES


def preflight():
    pending = []
    checks = (
        ("Recurring Payment Agreement", {"agreement_status": ["in", [
            "Pending Approval", "Approved", "Active", "Suspended"]]}),
        ("Recovery Payment Instruction", {"instruction_status": "Active"}),
        ("Recovery Lifecycle Request", {"request_status": "Pending Approval"}),
        ("Recovery Financial Review", {"review_status": "Open"}),
        ("Recovery Communication Message", {"status": ["in", ["Queued", "Sending", "Unknown"]]}),
        ("Recovery Communication Policy", {"enabled": 1}),
        ("Credit Hold Request", {"request_status": "Pending"}),
        ("Credit Limit Request", {"request_status": "Pending"}),
        ("Temporary Credit Request", {"request_status": "Pending"}),
    )
    for doctype, filters in checks:
        # Avoid importing controllers from the retired applications.
        if frappe.db.table_exists(doctype) and frappe.db.exists("DocType", doctype):
            if frappe.db.exists(doctype, filters):
                pending.append(doctype)
    if frappe.db.table_exists("Recovery Sales Policy") and frappe.db.exists("DocType", "Recovery Sales Policy"):
        for field in ("sales_order_mode", "delivery_note_mode", "sales_invoice_mode"):
            if frappe.db.exists("Recovery Sales Policy", {field: ["in", ["Warning", "Block"]]}):
                pending.append("Recovery Sales Policy")
                break
    commitment = "Customer Payment Commitment"
    if frappe.db.table_exists(commitment) and frappe.db.has_column(commitment, "commitment_type"):
        if frappe.db.exists(commitment, {"commitment_type": ["in", ["One-time", "Recurring Installment"]],
                                         "commitment_status": ["in", list(ACTIVE_STATUSES)]}):
            pending.append("open advanced payment promises")
    if pending:
        frappe.throw("Recovery upgrade paused. Use the prior release to resolve or disable: "
                     + ", ".join(pending) + ". No automatic conversion was performed.")
