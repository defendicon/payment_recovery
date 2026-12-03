import frappe

from frappe.model.document import Document


class CustomerPaymentCommitment(Document):

    def validate(self):

        from payment_recovery.commitments.service import (
            validate_document,
        )

        validate_document(self)


    def on_trash(self):

        frappe.throw(
            "Commitment history cannot be deleted. "
            "Use the authorized lifecycle service."
        )
