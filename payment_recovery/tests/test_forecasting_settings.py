"""Site-free tests: python -m unittest payment_recovery.tests.test_forecasting_settings."""

import unittest
from unittest.mock import Mock, patch

import frappe

from payment_recovery.forecasting.settings import (
    DAY_SETTINGS,
    FORECAST_FLAGS,
    validate_forecasting_settings,
)
from payment_recovery.patches import set_forecast_retention_default as default_patch
from payment_recovery.payment_recovery.doctype.payment_recovery_settings import (
    payment_recovery_settings as controller,
)


class Settings(dict):
    def set(self, field, value):
        self[field] = value


def reject(message):
    raise ValueError(message)


class ForecastSettingsTests(unittest.TestCase):
    def setUp(self):
        self.throw = patch.object(frappe, "throw", side_effect=reject)
        self.translate = patch("payment_recovery.forecasting.settings._", side_effect=lambda s: s)
        self.throw.start()
        self.translate.start()
        self.addCleanup(self.throw.stop)
        self.addCleanup(self.translate.stop)

    def test_blank_days_receive_defaults_without_activating_flags(self):
        for blank in (None, ""):
            with self.subTest(blank=blank):
                settings = Settings({field: blank for field, *_ in DAY_SETTINGS})
                settings.update({field: 0 for field in FORECAST_FLAGS})
                validate_forecasting_settings(settings)
                for field, _, default, *_ in DAY_SETTINGS:
                    self.assertEqual(settings[field], default)
                self.assertTrue(all(settings[field] == 0 for field in FORECAST_FLAGS))

    def test_boundaries_and_explicit_values_are_preserved(self):
        for field, _, _, minimum, maximum in DAY_SETTINGS:
            for value in (minimum, maximum, str(minimum)):
                with self.subTest(field=field, value=value):
                    settings = Settings({field: value})
                    validate_forecasting_settings(settings)
                    self.assertEqual(settings[field], value)

    def test_invalid_days_rejected_even_when_forecasting_disabled(self):
        for field, _, _, minimum, maximum in DAY_SETTINGS:
            for value in (0, minimum - 1, maximum + 1, -1, 1.5, "90.5", "bad", "NaN", "Infinity", True, False):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        validate_forecasting_settings(Settings({field: value, "enable_forecasting": 0}))

    def test_flags_are_validated_and_not_rewritten(self):
        for field in FORECAST_FLAGS:
            for value in (0, 1, "0", "1", False, True, None, ""):
                settings = Settings({field: value})
                validate_forecasting_settings(settings)
                self.assertEqual(settings[field], value)
            for value in (-1, 2, "false", "yes", "NaN", 0.5):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        validate_forecasting_settings(Settings({field: value}))

    def test_independent_flags_and_unrelated_settings_preserved(self):
        settings = Settings({field: 1 for field in FORECAST_FLAGS})
        settings.update(enable_forecasting=0, company="Synthetic Company", enabled=0)
        before = dict(settings)
        validate_forecasting_settings(settings)
        for field, value in before.items():
            self.assertEqual(settings[field], value)

    def test_controller_keeps_aging_validation_and_calls_forecast_validation(self):
        settings = Settings()
        with patch.object(controller, "get_config") as aging, patch.object(
            controller, "validate_forecasting_settings"
        ) as forecasting, patch.object(controller, "validate_legacy_identity") as identity, patch.object(
            controller, "require_legacy_access"
        ) as access:
            controller.PaymentRecoverySettings.validate(settings)
        access.assert_called_once_with(settings)
        identity.assert_called_once_with(settings)
        aging.assert_called_once_with(settings)
        forecasting.assert_called_once_with(settings)


class RetentionDefaultPatchTests(unittest.TestCase):
    def test_patch_is_idempotent_and_only_changes_missing_retention(self):
        for initial in (None, "", "90", "3650", 0, "0", "invalid"):
            with self.subTest(initial=initial):
                state = {"value": initial}
                db = Mock()
                db.get_value.side_effect = lambda *a, **kw: state["value"]

                def persist(doctype, field, value, **kwargs):
                    self.assertEqual((doctype, field), ("Payment Recovery Settings", "forecast_retention_days"))
                    self.assertEqual(kwargs, {"update_modified": False})
                    state["value"] = value

                db.set_single_value.side_effect = persist
                with patch.object(default_patch.frappe, "db", db):
                    default_patch.execute()
                    default_patch.execute()
                missing = initial is None or initial == ""
                self.assertEqual(state["value"], 365 if missing else initial)
                self.assertEqual(db.set_single_value.call_count, int(missing))
                db.get_value.assert_called_with(
                    "Singles",
                    {"doctype": "Payment Recovery Settings", "field": "forecast_retention_days"},
                    "value", for_update=True, order_by="field",
                )
                db.commit.assert_not_called()

    def test_patch_registered_once_after_model_sync(self):
        from pathlib import Path

        entries = (Path(default_patch.__file__).parents[1] / "patches.txt").read_text()
        name = "payment_recovery.patches.set_forecast_retention_default"
        self.assertEqual(entries.splitlines().count(name), 1)
        self.assertGreater(entries.index(name), entries.index("[post_model_sync]"))


if __name__ == "__main__":
    unittest.main()
