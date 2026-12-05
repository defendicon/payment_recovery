import frappe
from frappe.model.document import Document
from frappe.utils import getdate
from payment_recovery.recovery import get_settings
from payment_recovery.configuration.scope import authorized_company
from payment_recovery.security.policies import (
    require, can_access_company, require_account,
)
from payment_recovery.forecasting.engine import money, ZERO


class RecoveryTarget(Document):

    def validate(self):
        with authorized_company(self.company, capability="manage_settings"):
            self.validate_company()

    def validate_company(self):

        require("manage_settings")

        settings = get_settings()

        if not settings.get("enable_recovery_targets"):
            frappe.throw("Recovery targets are disabled.")

        if self.company != settings.company:
            frappe.throw("Recovery company mismatch.")

        if not can_access_company(self.company):
            frappe.throw("Company access denied.", frappe.PermissionError)

        self.currency = frappe.db.get_value(
            "Company", self.company, "default_currency"
        )

        if not self.from_date or not self.to_date:
            frappe.throw("Target period is required.")

        start = getdate(self.from_date)
        end = getdate(self.to_date)

        if end < start or (end - start).days > 365:
            frappe.throw("Invalid target period.")

        if money(self.target_amount or 0) <= ZERO:
            frappe.throw("Target amount must be positive.")

        if self.target_scope == "Company":
            self.customer = None
            self.assigned_user = None

        elif self.target_scope == "Officer":
            self.customer = None

            if not self.assigned_user:
                frappe.throw("Recovery officer is required.")

            from payment_recovery.assignment import validate_officer

            validate_officer(self.assigned_user, self.company)

        elif self.target_scope == "Customer":
            self.assigned_user = None

            if not self.customer:
                frappe.throw("Customer is required.")

            name = frappe.db.get_value(
                "Customer Recovery Account",
                {
                    "company": self.company,
                    "customer": self.customer,
                },
                "name",
            )

            if not name:
                frappe.throw("Recovery account not found.")

            account = frappe.get_doc(
                "Customer Recovery Account", name
            )

            require_account(account, "view_dashboard")
            account.check_permission("read")

        else:
            frappe.throw("Invalid target scope.")

        if self.target_status not in ("Active", "Inactive"):
            frappe.throw("Invalid target status.")

        from payment_recovery.forecasting.access import (
            target_allowed,
        )

        if not target_allowed(self, frappe.session.user):
            frappe.throw(
                "Recovery target scope access denied.",
                frappe.PermissionError,
            )

        # Phase 5 transaction-level target lock
        # Serialize target writes for the configured company.

        locked = frappe.db.sql(
            """
            SELECT name
            FROM `tabCompany`
            WHERE name = %s
            FOR UPDATE
            """,
            (self.company,),
        )

        if not locked:
            frappe.throw("Recovery company not found.")

        if self.target_status == "Active":

            filters = {
                "company": self.company,
                "target_scope": self.target_scope,
                "target_status": "Active",
                "from_date": ["<=", self.to_date],
                "to_date": [">=", self.from_date],
                "name": ["!=", self.name or ""],
            }

            if self.target_scope == "Officer":
                filters["assigned_user"] = self.assigned_user

            if self.target_scope == "Customer":
                filters["customer"] = self.customer

            # A locking read sees the latest committed
            # rows after acquiring the company lock.

            conditions = [
                "company = %(company)s",
                "target_scope = %(target_scope)s",
                "target_status = 'Active'",
                "from_date <= %(to_date)s",
                "to_date >= %(from_date)s",
                "name != %(name)s",
            ]

            params = {
                "company": self.company,
                "target_scope": self.target_scope,
                "to_date": self.to_date,
                "from_date": self.from_date,
                "name": self.name or "",
            }

            if self.target_scope == "Officer":
                conditions.append(
                    "assigned_user = %(assigned_user)s"
                )
                params["assigned_user"] = self.assigned_user

            if self.target_scope == "Customer":
                conditions.append(
                    "customer = %(customer)s"
                )
                params["customer"] = self.customer

            overlap = frappe.db.sql(
                "SELECT name FROM `tabRecovery Target` WHERE "
                + " AND ".join(conditions)
                + " LIMIT 1 FOR UPDATE",
                params,
            )

            if overlap:
                frappe.throw(
                    "An overlapping active target exists."
                )
