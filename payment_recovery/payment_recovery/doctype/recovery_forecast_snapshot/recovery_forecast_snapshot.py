import frappe
from frappe.model.document import Document
from payment_recovery.forecasting.snapshots import (
    AUTHORIZED_SNAPSHOT,
    verify_snapshot,
)


class RecoveryForecastSnapshot(Document):

    def before_insert(self):
        self.validate()

    def before_validate(self):
        self.validate()

    def before_change(self):
        frappe.throw("Forecast snapshots are immutable.", frappe.PermissionError)

    def validate(self):

        if not self.is_new():
            frappe.throw("Forecast snapshots are immutable.")

        if AUTHORIZED_SNAPSHOT.get() is not self:
            frappe.throw(
                "Use the authorized forecast snapshot service.",
                frappe.PermissionError,
            )

        verify_snapshot(self)

    def on_trash(self):

        # Phase 5 authorized snapshot retention

        from payment_recovery.forecasting.retention import (
            AUTHORIZED_RETENTION,
        )

        if AUTHORIZED_RETENTION.get() != self.name:

            frappe.throw(
                "Forecast snapshots cannot be deleted directly."
            )
