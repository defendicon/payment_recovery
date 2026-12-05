from frappe.model.document import Document

from payment_recovery.credit.aging_risk import get_config
from payment_recovery.forecasting.settings import validate_forecasting_settings
from payment_recovery.configuration.registry import validate_legacy_identity
from payment_recovery.configuration.access import require_legacy_access


class PaymentRecoverySettings(Document):

    def validate(self):
        require_legacy_access(self)
        validate_legacy_identity(self)
        get_config(self)
        validate_forecasting_settings(self)
