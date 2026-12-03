import frappe

from frappe.model.document import Document


class RecoveryPaymentInstruction(Document):

    def validate(self):

        from payment_recovery.commitments.instructions import (
            validate_document,
        )

        validate_document(self)

    def on_trash(self):

        frappe.throw(
            "Payment instruction history cannot be deleted."
        )
