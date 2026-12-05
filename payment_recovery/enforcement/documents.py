"""Native validated configuration and immutable service-owned sales evidence."""
from contextvars import ContextVar

import frappe
from frappe import _
from frappe.model.document import Document

from payment_recovery.enforcement import access, policy
from payment_recovery.forecasting.settings import _integer

AUTHORIZED = ContextVar('recovery_sales_service_document', default=None)


class SalesPolicy(Document):
    def before_validate(self):
        self.validate()

    def before_change(self):
        access.deny()

    def validate(self):
        if not access.company_allowed(self.company, manage=True):
            access.deny()
        old = self.get_doc_before_save()
        if old and old.company != self.company:
            frappe.throw(_('Sales policy company cannot change.'))
        for field in ('sales_order_mode', 'delivery_note_mode', 'sales_invoice_mode'):
            if self.get(field) not in policy.MODES:
                frappe.throw(_('Choose OFF, Warning or Block for each sales document.'))
        for field in ('check_credit_hold', 'check_approved_limit', 'require_approved_limit',
                      'check_overdue_invoices', 'check_broken_promises', 'check_risk'):
            _integer(self.get(field) or 0, field, 0, 1)
        _integer(self.overdue_days, 'Overdue Days', 0, 3650)
        for field in ('overdue_threshold', 'broken_threshold'):
            try:
                if policy.number(self.get(field)) < 0:
                    raise ValueError('Thresholds cannot be negative.')
            except ValueError as exc:
                frappe.throw(_(str(exc)))
        if self.risk_severity not in ('Review', 'Warning', 'High', 'Critical'):
            frappe.throw(_('Choose a valid risk severity.'))

    def on_trash(self):
        frappe.throw(_('Retain sales policy history. Set every mode to OFF to disable it.'))


class ServiceEvidence(Document):
    def before_insert(self):
        self.validate()

    def before_validate(self):
        self.validate()

    def validate(self):
        if AUTHORIZED.get() is not self:
            access.deny()
        if self.doctype == access.EVENT and not self.is_new():
            frappe.throw(_('Sales decisions are append-only.'), frappe.PermissionError)
        if self.sales_doctype not in policy.DOCUMENTS:
            access.deny()
        source = frappe.db.get_value(self.sales_doctype, self.sales_document,
            ['company', 'customer'], as_dict=True)
        if not source or (source.company, source.customer) != (self.company, self.customer):
            access.deny()

    def before_change(self):
        access.deny()

    def on_trash(self):
        access.deny()


def insert_evidence(doctype, values):
    doc = frappe.get_doc(dict(doctype=doctype, **values))
    token = AUTHORIZED.set(doc)
    try:
        # Native sales writers need not hold management permissions on audit rows.
        # The internal service has already validated exact company/source identity.
        return doc.insert(ignore_permissions=True)
    finally:
        AUTHORIZED.reset(token)
