"""Forecast lookup indexes; installation/migration only, never financial requests."""
import frappe
from payment_recovery.commitments.indexes import index_columns

INDEXES = (
    ('Recovery Forecast Snapshot', 'pr_forecast_period_idx',
        ('company', 'forecast_date', 'from_date', 'to_date')),
    ('Recovery Target', 'pr_target_overlap_idx',
        ('company', 'target_scope', 'target_status', 'from_date', 'to_date')),
    ('Recovery Assignment Log', 'pr_assignment_history_idx',
        ('recovery_account', 'assigned_on')),
)


def ensure_indexes():
    for doctype, name, columns in INDEXES:
        existing = index_columns(doctype, name)
        if existing and existing != columns:
            frappe.throw('Forecast index definition mismatch: ' + name)
        if not existing:
            frappe.db.add_index(doctype, list(columns), index_name=name)
        if index_columns(doctype, name) != columns:
            frappe.throw('Forecast index verification failed: ' + name)
