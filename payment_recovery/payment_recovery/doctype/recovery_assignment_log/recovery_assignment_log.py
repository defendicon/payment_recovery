import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime

from payment_recovery.assignment_log import AUTHORIZED_LOG


class RecoveryAssignmentLog(Document):
    def before_insert(self):
        self.validate()

    def before_validate(self):
        # Frappe runs this even when ignore_validate is set.
        self.validate()

    def validate(self):
        if not self.is_new():
            self._immutable()

        authorized = AUTHORIZED_LOG.get()
        if authorized is None or authorized[0] is not self:
            frappe.throw(
                _("Use the authorized assignment log service."),
                frappe.PermissionError,
            )

        if (
            self.assigned_by != authorized[1]
            or self.assigned_by != frappe.session.user
            or self.assigned_by in (None, "", "Guest")
            or not self.assigned_on
            or get_datetime(self.assigned_on) != authorized[2]
        ):
            frappe.throw(_("Assignment audit actor or timestamp mismatch."))

        if not self.recovery_account:
            frappe.throw(_("Assignment audit recovery account is required."))

        account = frappe.db.get_value(
            "Customer Recovery Account",
            self.recovery_account,
            ["company", "customer", "assigned_user"],
            as_dict=True,
        )
        if (
            not account
            or not self.company
            or not self.customer
            or self.company != account.company
            or self.customer != account.customer
            or not self.new_officer
            or self.new_officer != account.assigned_user
        ):
            frappe.throw(_("Assignment audit account scope or officer mismatch."))

        # Historical officers may now be disabled or have lost their roles.
        for user in (self.previous_officer, self.new_officer, self.assigned_by):
            if user and not frappe.db.exists("User", user):
                frappe.throw(_("Assignment audit user does not exist."))

        if (
            not isinstance(self.reason, str)
            or not self.reason.strip()
            or len(self.reason) > 1000
        ):
            frappe.throw(_("Enter an assignment reason of up to 1000 characters."))

        count = self.commitments_updated
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            frappe.throw(_("Assignment audit commitment count must be a nonnegative integer."))

    def before_change(self):
        # db_set bypasses validate, but invokes before_change before writing.
        self._immutable()

    def on_trash(self):
        self._immutable()

    def _immutable(self):
        frappe.throw(_("Assignment logs are append-only."), frappe.PermissionError)
