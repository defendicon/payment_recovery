"""Sales recovery evidence indexes; migration only, never a business request."""
import frappe
from payment_recovery.commitments.indexes import index_columns

INDEXES = (
    ('Recovery Sales Decision','pr_sales_decision_source_idx',
     ('company','customer','sales_doctype','sales_document','decided_on')),
    ('Recovery Sales Exception','pr_sales_exception_use_idx',
     ('company','customer','sales_doctype','sales_document','status')),
    ('Recovery Sales Exception','pr_sales_exception_request_idx',
     ('company','sales_doctype','sales_document','requested_by')),
)


def ensure_indexes():
    for doctype,name,columns in INDEXES:
        existing = index_columns(doctype,name)
        if existing and existing != columns:
            frappe.throw('Sales enforcement index definition mismatch: ' + name)
        if not existing:
            frappe.db.add_index(doctype,list(columns),index_name=name)
        if index_columns(doctype,name) != columns:
            frappe.throw('Sales enforcement index verification failed: ' + name)
