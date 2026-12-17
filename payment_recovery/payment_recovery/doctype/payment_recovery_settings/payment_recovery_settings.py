from frappe.model.document import Document

from payment_recovery.configuration.registry import validate_legacy_identity, resolve_receivable
from payment_recovery.configuration.access import require_legacy_access


class PaymentRecoverySettings(Document):

    def before_validate(self):
        require_legacy_access(self)
        if self.company:
            resolve_receivable(self, self.company)

    def validate(self):
        require_legacy_access(self)
        validate_legacy_identity(self)
