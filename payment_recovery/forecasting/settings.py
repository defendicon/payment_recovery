"""Server-side forecasting settings validation without changing activation flags."""

from decimal import Decimal, InvalidOperation

import frappe
from frappe import _


FORECAST_FLAGS = (
    "enable_forecasting",
    "enable_recurring_forecast",
    "enable_behavioral_forecast",
    "enable_recovery_targets",
    "enable_forecast_snapshots",
    "enable_automatic_forecast",
    "enable_forecast_retention",
)

DAY_SETTINGS = (
    ("forecast_horizon", "Forecast Horizon (Days)", 30, 1, 90),
    ("forecast_history_days", "Historical Analysis (Days)", 90, 30, 365),
    ("forecast_retention_days", "Snapshot Retention Days", 365, 90, 3650),
)


def _integer(value, label, minimum, maximum):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        number = Decimal("NaN")
    if (
        isinstance(value, bool)
        or not number.is_finite()
        or number != number.to_integral_value()
        or not minimum <= number <= maximum
    ):
        frappe.throw(
            _("{0} must be a whole number between {1} and {2}.").format(
                _(label), minimum, maximum
            )
        )
    return int(number)


def validate_forecasting_settings(settings):
    """Validate even while disabled; retain independent feature preferences."""
    for field in FORECAST_FLAGS:
        value = settings.get(field)
        if value is None or value == "":
            continue
        _integer(int(value) if isinstance(value, bool) else value, field, 0, 1)

    for field, label, default, minimum, maximum in DAY_SETTINGS:
        value = settings.get(field)
        if value is None or value == "":
            settings.set(field, default)
        else:
            _integer(value, label, minimum, maximum)
