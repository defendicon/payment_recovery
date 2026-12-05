"""Shared company authorization for API/native/job integration.

Registry membership and execution context are additional restrictions; neither
replaces native company permissions, customer scope or source-document checks.
Native scope hooks and operational APIs/reports use these helpers. Job dispatch
selects explicit identities and retains native named-user checks inside each unit.
"""
from contextlib import contextmanager
from functools import wraps
from inspect import signature

import frappe
from frappe import _

from payment_recovery.configuration.context import company_context, current_company
from payment_recovery.configuration.policy import resolve_company
from payment_recovery.configuration.registry import configured_companies, default_company
from payment_recovery.security.policies import can


def permitted_companies(user=None, *, capability='view_dashboard'):
    user = user or frappe.session.user
    from payment_recovery.security.read_scope import identity_fact
    return list(identity_fact(('permitted_companies', user, current_company(), capability),
        lambda: tuple(_permitted_companies(user, capability))))


def _permitted_companies(user, capability):
    if not can(capability, user):
        return []
    context = current_company()
    return [company for company in configured_companies()
            if (not context or context == company) and frappe.has_permission(
                'Company', 'read', doc=company, user=user, ignore_share_permissions=True)]


def authorize_company(company=None, *, capability='view_dashboard'):
    try:
        selected = resolve_company(company, context=current_company(), default=default_company())
    except ValueError:
        frappe.throw(_('Recovery company scope access denied.'), frappe.PermissionError)
    if selected not in permitted_companies(capability=capability):
        frappe.throw(_('Recovery company scope access denied.'), frappe.PermissionError)
    return selected


@contextmanager
def authorized_company(company=None, *, capability='view_dashboard'):
    selected = authorize_company(company, capability=capability)
    with company_context(selected):
        yield selected


def company_endpoint(*, capability='view_dashboard'):
    """Scope a native API whose signature explicitly accepts optional company.

    Keep the real signature for Frappe argument filtering. Context is never read
    from form_dict and never survives the call. Nested calls cannot change scope.
    """
    def decorate(function):
        parameters = signature(function)
        if 'company' not in parameters.parameters:
            raise TypeError('Company endpoints require an explicit company argument')

        @wraps(function)
        def wrapped(*args, **kwargs):
            arguments = parameters.bind(*args, **kwargs)
            with authorized_company(arguments.arguments.get('company'), capability=capability):
                return function(*args, **kwargs)
        return wrapped
    return decorate
