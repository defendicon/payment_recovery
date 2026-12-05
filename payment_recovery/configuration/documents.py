"""Additional-company configuration, with no duplicated default-company source."""
from decimal import Decimal, InvalidOperation

import frappe
from frappe import _
from frappe.model.document import Document

from payment_recovery.configuration.access import allowed, deny
from payment_recovery.configuration.policy import company_name, validate_account_binding
from payment_recovery.configuration.registry import default_company
from payment_recovery.credit.aging_risk import get_config
from payment_recovery.forecasting.settings import _integer, validate_forecasting_settings


class CompanySettings(Document):
    def before_validate(self):
        self.validate()

    def before_change(self):
        frappe.throw(_('Save company settings through document validation.'), frappe.PermissionError)

    def validate(self):
        if not allowed(self.company, frappe.session.user):
            deny()
        try:
            company_name(self.company)
        except ValueError as exc:
            frappe.throw(_(str(exc)))
        if self.company == default_company(lock=True):
            frappe.throw(_('Edit the default company in Payment Recovery Settings.'))
        old = self.get_doc_before_save()
        if old and old.company != self.company:
            frappe.throw(_('The configuration company cannot be changed.'))
        account = frappe.db.get_value('Account', self.receivable_account,
            ['company', 'account_type', 'is_group', 'account_currency'], as_dict=True)
        try:
            validate_account_binding(self.company, account)
        except ValueError as exc:
            frappe.throw(_(str(exc)))
        self.company_currency = frappe.db.get_value('Company', self.company, 'default_currency')
        if not self.company_currency or account.account_currency != self.company_currency:
            frappe.throw(_('Recovery receivable account must use the company currency.'))
        for field in self.meta.fields:
            if field.fieldtype == 'Check':
                _integer(self.get(field.fieldname) or 0, field.label, 0, 1)
        for field in ('minimum_balance', 'high_priority_balance'):
            try:
                value = Decimal(str(self.get(field)))
            except (InvalidOperation, ValueError, TypeError):
                value = Decimal('NaN')
            if not value.is_finite() or value < 0:
                frappe.throw(_('Recovery thresholds must be finite nonnegative amounts.'))
        for field in ('default_interval', 'high_priority_interval'):
            _integer(self.get(field), field, 1, 3650)
        get_config(self)
        validate_forecasting_settings(self)
        for field in ('default_recovery_user', 'installment_scheduler_user',
                      'advanced_matching_scheduler_user'):
            user = self.get(field)
            if user and not frappe.db.get_value('User', user, 'enabled'):
                frappe.throw(_('Recovery configuration users must be enabled.'))

    def on_trash(self):
        frappe.throw(_('Company configuration must be retained for recovery history. Disable its automation instead.'))
