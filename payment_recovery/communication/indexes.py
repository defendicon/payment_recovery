"""Communication lookup indexes, migration-only; never called during a send."""
import frappe
from payment_recovery.commitments.indexes import index_columns

INDEXES = (
    ('Recovery Escalation','pr_escalation_reminder_idx',
     ('company','status','next_reminder_on')),
    ('Recovery Communication Message','pr_communication_frequency_idx',
     ('recovery_account','channel','initiated_on')),
    ('Recovery Communication Message','pr_communication_queue_idx',
     ('company','status','next_attempt_on')),
    ('Recovery Communication Event','pr_communication_timeline_idx',
     ('message','recorded_on')),
)


def ensure_indexes():
    for doctype,name,columns in INDEXES:
        existing = index_columns(doctype,name)
        if existing and existing != columns:
            frappe.throw('Communication index definition mismatch: ' + name)
        if not existing:
            frappe.db.add_index(doctype,list(columns),index_name=name)
        if index_columns(doctype,name) != columns:
            frappe.throw('Communication index verification failed: ' + name)
