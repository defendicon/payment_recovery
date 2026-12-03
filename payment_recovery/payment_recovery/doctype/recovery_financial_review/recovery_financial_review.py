import frappe
from frappe.model.document import Document

class RecoveryFinancialReview(Document):
    def validate(self):
        from payment_recovery.commitments.review import AUTHORIZED
        if AUTHORIZED.get() is not self:
            frappe.throw("Use the financial review service.", frappe.PermissionError)
        if not self.is_new():
            before = self.get_doc_before_save()
            if not before:
                frappe.throw("Missing original review record.")
            for key in ("review_key", "recovery_account", "company", "customer",
                        "operation", "reference_name", "first_seen"):
                if self.get(key) != before.get(key):
                    frappe.throw("Immutable financial review identity.")
    def on_trash(self):
        frappe.throw("Financial review history cannot be deleted.")
