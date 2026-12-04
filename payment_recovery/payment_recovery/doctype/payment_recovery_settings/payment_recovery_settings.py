from frappe.model.document import Document

from payment_recovery.credit.aging_risk import get_config
from payment_recovery.forecasting.settings import validate_forecasting_settings


class PaymentRecoverySettings(Document):

    def validate(self):
        get_config(self)
        validate_forecasting_settings(self)
