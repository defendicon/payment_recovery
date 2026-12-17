from frappe.model.document import Document

from payment_recovery.configuration.registry import validate_legacy_identity
from payment_recovery.configuration.access import require_legacy_access


class PaymentRecoverySettings(Document):

    def validate(self):
        require_legacy_access(self)
        validate_legacy_identity(self)
