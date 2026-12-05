"""Preserve native status methods while covering reopen outside save/submit."""
import frappe
from frappe import _

from payment_recovery.enforcement import engine
from payment_recovery.enforcement.exposure import lock_customer


class SalesStatusEnforcementMixin:
    def update_status(self, status):
        # Native Sales Order/Delivery Note reopen writes directly and does not
        # run save lifecycle hooks. Close remains an unrestricted reduction.
        config = engine.active_policy(self) if status != 'Closed' else None
        if config:
            lock_customer(self.customer)
            rows = frappe.db.sql('SELECT company,customer,docstatus,status FROM `tab' + self.doctype +
                '` WHERE name=%s FOR UPDATE', (self.name,), as_dict=True)
            if (not rows or rows[0].company != self.company or rows[0].customer != self.customer
                    or rows[0].docstatus != self.docstatus or rows[0].status != self.status):
                frappe.throw(_('Sales document changed. Refresh before changing its status.'))
        result = super().update_status(status)
        if config:
            engine.after_sales(self, method='status_reopen')
        return result
