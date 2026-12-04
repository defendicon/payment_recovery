"""Transactional retention evidence, with no customer payload duplication."""

from contextvars import ContextVar

import frappe
from frappe.utils import now_datetime

AUTHORIZED_EVENT = ContextVar("authorized_forecast_retention_event", default=None)
EVENT = "Recovery Forecast Retention Event"


def record_deletion(snapshot, cutoff, days):
    """Called only by retention, inside its deletion savepoint; never commits."""
    from payment_recovery.forecasting.retention import AUTHORIZED_RETENTION

    if AUTHORIZED_RETENTION.get() != snapshot.name:
        frappe.throw("Retention audit requires authorized service context.", frappe.PermissionError)

    event = frappe.get_doc({
        "doctype": EVENT,
        "snapshot_id": snapshot.name,
        "snapshot_hash": snapshot.snapshot_hash,
        "company": snapshot.company,
        "forecast_date": snapshot.forecast_date,
        "from_date": snapshot.from_date,
        "to_date": snapshot.to_date,
        "actor": frappe.session.user,
        "recorded_on": now_datetime(),
        "cutoff": cutoff,
        "retention_days": days,
        "reason": "Completed forecast exceeded configured retention period.",
        "outcome": "Deleted",
        "operation": "payment_recovery.forecasting.retention.run_retention",
    })
    token = AUTHORIZED_EVENT.set(event)
    try:
        event.insert(ignore_permissions=True)
    finally:
        AUTHORIZED_EVENT.reset(token)
    return event.name
