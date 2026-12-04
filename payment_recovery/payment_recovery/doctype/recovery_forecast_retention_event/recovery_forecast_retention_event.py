import frappe
from frappe.model.document import Document

from payment_recovery.forecasting.retention_audit import AUTHORIZED_EVENT


class RecoveryForecastRetentionEvent(Document):
    def before_insert(self):
        self.validate()

    def before_validate(self):
        self.validate()

    def validate(self):
        if not self.is_new() or AUTHORIZED_EVENT.get() is not self:
            frappe.throw("Retention audit records are service-created and immutable.", frappe.PermissionError)

    def on_trash(self):
        frappe.throw("Retention audit records cannot be deleted.", frappe.PermissionError)

    def before_change(self):
        frappe.throw("Retention audit records are immutable.", frappe.PermissionError)
