import frappe

from frappe.model.document import Document


class RecoveryLifecycleRequest(Document):

    def validate(self):

        from payment_recovery.commitments.lifecycle import (
            validate_request_document,
        )

        validate_request_document(self)

    def on_trash(self):

        frappe.throw(
            "Lifecycle approval history cannot be deleted."
        )
