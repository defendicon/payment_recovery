import frappe
from frappe import _
from frappe.model.document import Document

from payment_recovery.account_identity import new_recovery_key


class CustomerRecoveryAccount(Document):
    def before_validate(self):
        # Runs even when a caller sets ignore_validate. Historical keys are
        # deliberately preserved, including legacy delimiter formats.
        if self.is_new() and not self.recovery_key:
            self.recovery_key = new_recovery_key(self.company, self.customer)
        self.validate_identity()

    def before_change(self):
        # Native db_set calls this before writing or its optional commit.
        self.validate_identity()

    def validate_identity(self):
        if not self.company or not self.customer or not self.recovery_key:
            frappe.throw(_('Recovery company, customer and key are required.'))
        if not self.is_new():
            old = frappe.db.get_value(self.doctype, self.name,
                ['company', 'customer', 'recovery_key'], as_dict=True, for_update=True)
            if old and any(old.get(field) != self.get(field)
                           for field in ('company', 'customer', 'recovery_key')):
                frappe.throw(_('Recovery account company, customer and key cannot be changed.'))
        # Friendly sequential denial; the native composite unique constraint
        # closes the independent-writer race regardless of arbitrary keys.
        duplicate = frappe.db.get_value(self.doctype,
            {'company': self.company, 'customer': self.customer, 'name': ['!=', self.name or '']},
            'name')
        if duplicate:
            frappe.throw(_('A recovery account already exists for this company and customer.'),
                         frappe.UniqueValidationError)
