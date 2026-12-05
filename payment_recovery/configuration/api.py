"""Constrained company-selector metadata; no financial/settings payload."""
import frappe

from payment_recovery.configuration.registry import default_company, SINGLE
from payment_recovery.configuration.scope import permitted_companies
from payment_recovery.security.policies import require, can


@frappe.whitelist(methods=['GET'])
def get_companies():
    require('view_dashboard')
    default = default_company()
    companies = permitted_companies()
    return {'default_company': default if default in companies else None,
            'can_initialize_default': bool(not default and can('manage_settings')
                and frappe.has_permission(SINGLE, 'write', ignore_share_permissions=True)),
            'companies': [{'company': company,
                           'currency': frappe.db.get_value('Company', company, 'default_currency'),
                           'is_default': company == default}
                          for company in companies]}
