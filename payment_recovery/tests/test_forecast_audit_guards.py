"""Document lifecycle guards, including serializable ignore_validate flags."""
import unittest
from unittest.mock import patch
import frappe
from payment_recovery.forecasting.retention_audit import AUTHORIZED_EVENT
from payment_recovery.payment_recovery.doctype.recovery_forecast_retention_event.recovery_forecast_retention_event import RecoveryForecastRetentionEvent
from payment_recovery.payment_recovery.doctype.recovery_forecast_snapshot.recovery_forecast_snapshot import RecoveryForecastSnapshot


class AuditGuardTests(unittest.TestCase):
    def document(self, cls):
        doc=object.__new__(cls)
        doc.__dict__.update({"__islocal":1,"flags":frappe._dict(),"name":"synthetic-document"})
        return doc

    def setUp(self):
        self.throw=patch.object(frappe,'throw',side_effect=PermissionError)
        self.throw.start()
        self.addCleanup(self.throw.stop)

    def test_forged_retention_event_cannot_skip_validation(self):
        doc=self.document(RecoveryForecastRetentionEvent)
        doc.flags.ignore_validate=True
        for lifecycle in ('before_insert','before_validate','on_trash','before_change'):
            with self.subTest(lifecycle=lifecycle),self.assertRaises(PermissionError):
                getattr(doc,lifecycle)()

    def test_retention_event_identity_and_append_only(self):
        doc=self.document(RecoveryForecastRetentionEvent)
        token=AUTHORIZED_EVENT.set(doc)
        try:
            doc.before_validate()
            other=self.document(RecoveryForecastRetentionEvent)
            with self.assertRaises(PermissionError):other.before_validate()
            with patch.object(doc,'is_new',return_value=False):
                with self.assertRaises(PermissionError):doc.before_validate()
            for lifecycle in ('on_trash','before_change'):
                with self.assertRaises(PermissionError):getattr(doc,lifecycle)()
        finally:AUTHORIZED_EVENT.reset(token)

    def test_forged_snapshot_cannot_skip_validation(self):
        doc=self.document(RecoveryForecastSnapshot)
        doc.flags.ignore_validate=True
        for lifecycle in ('before_insert','before_validate','on_trash','before_change'):
            with self.subTest(lifecycle=lifecycle),self.assertRaises(PermissionError):
                getattr(doc,lifecycle)()


if __name__=='__main__':unittest.main()
