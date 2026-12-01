from frappe.model.document import Document

from payment_recovery.credit.aging_risk import get_config


class PaymentRecoverySettings(Document):

    def validate(self):
        get_config(self)
