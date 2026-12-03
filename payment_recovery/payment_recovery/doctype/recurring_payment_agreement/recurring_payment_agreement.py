import frappe

from frappe.model.document import Document


class RecurringPaymentAgreement(Document):

    def validate(self):

        from payment_recovery.commitments.agreements import (
            validate_document,
        )

        validate_document(self)

    def on_trash(self):

        frappe.throw(
            "Recurring agreements must be retired "
            "through the authorized lifecycle service."
        )
