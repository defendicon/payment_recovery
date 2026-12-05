import frappe

from frappe.model.document import Document


class RecoveryPaymentAllocation(Document):

    def validate(self):

        from payment_recovery.recovery import get_settings

        settings = get_settings(self.company)

        if settings.enable_purpose_matching:

            from payment_recovery.commitments.allocation import (
                validate_document,
            )

            validate_document(self)

        elif not settings.enable_payment_matching:

            frappe.throw(
                "Payment allocation is disabled.",
                frappe.PermissionError,
            )

    def on_trash(self):

        frappe.throw(
            "Payment allocation history cannot be deleted."
        )
