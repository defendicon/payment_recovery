"""Company transaction boundaries for registered jobs and durable child work.

Only the scheduler identity may enumerate configurations. Each company's pending
transaction ends before the next starts. Existing committed stages/outbox claims
stay durable; failures roll back pending work, never replay transport or undo
another company's committed work. Services still enforce native permissions.
"""
from functools import wraps
from hashlib import sha256
from inspect import signature

import frappe

from payment_recovery.configuration.context import company_context, current_company
from payment_recovery.configuration.policy import resolve_company
from payment_recovery.configuration.registry import configured_companies, default_company


def company_lock_name(prefix):
    """Keep legacy interactive locks; scheduled locks include site and company."""
    company = current_company()
    if not company:
        return prefix
    identity = frappe.local.site + '\0' + company
    return prefix + ':' + sha256(identity.encode()).hexdigest()


def run_companies(method, company=None):
    """Transaction owner: never call from an interactive or larger transaction."""
    if frappe.session.user != 'Administrator':
        frappe.throw('Company automation requires scheduler context.', frappe.PermissionError)
    selected = configured_companies()
    requested = company or current_company()
    if requested:
        requested = resolve_company(company, context=current_company())
        if requested not in selected:
            frappe.throw('Recovery company is not configured.', frappe.PermissionError)
        selected = [requested]
    default = default_company()
    # Finish identity enumeration before independently retryable transaction units.
    frappe.db.rollback()
    results = {}
    actor = frappe.session.user
    for identity in selected:
        try:
            with company_context(identity):
                with frappe.cache.lock(company_lock_name('pr-company-job:' + method),
                                       timeout=3600, blocking_timeout=1):
                    result = frappe.get_attr(method)()
                    frappe.db.commit()
                    results[identity] = result if result is not None else {'status': 'DISABLED'}
        except Exception as exc:
            frappe.db.rollback()
            # Do not persist exception text: transport/contact errors may contain PII.
            frappe.log_error(title='Recovery company job failed',
                             message=method + '\n' + identity + '\n' + type(exc).__name__)
            # The failed business unit was rolled back. Persist only its error
            # evidence before starting another company's transaction.
            frappe.db.commit()
            if len(selected) == 1:
                raise
            results[identity] = {'status': 'FAILED', 'error_type': type(exc).__name__}
        finally:
            frappe.db.rollback()
            if frappe.session.user != actor:
                frappe.set_user(actor)
    if len(selected) == 1:
        return results[selected[0]]
    # Keep the default company's existing result fields for legacy monitoring.
    result = dict(results.get(default) or {'status': 'DISABLED'})
    if any(row.get('status') in ('FAILED', 'PARTIAL_FAILURE') for row in results.values()):
        result['status'] = 'PARTIAL_FAILURE'
    elif results and all(row.get('status') == 'DISABLED' for row in results.values()):
        result['status'] = 'DISABLED'
    elif results and result.get('status') == 'DISABLED':
        result['status'] = 'SUCCESS'
    return {**result, 'companies': results} if results else result


def bound_company_job(doctype, argument):
    """Resolve durable source identity before flags/settings, including old jobs.

    The optional explicit company must match the stored source and any enclosing
    context. This selects configuration only; named scheduler-user authorization
    and document/reference validation remain inside the original job.
    """
    def decorate(function):
        parameters = signature(function)

        @wraps(function)
        def wrapped(*args, **kwargs):
            values = parameters.bind(*args, **kwargs).arguments
            identity = frappe.db.get_value(doctype, values[argument], 'company')
            try:
                requested = resolve_company(values.get('company'), context=current_company(), default=identity)
            except ValueError:
                frappe.throw('Recovery job company binding denied.', frappe.PermissionError)
            if not identity or requested != identity or identity not in configured_companies():
                frappe.throw('Recovery job company binding denied.', frappe.PermissionError)
            with company_context(identity):
                return function(*args, **kwargs)
        return wrapped
    return decorate


def scheduled_recovery_cycle(company=None):
    return run_companies('payment_recovery.scheduler.run_recovery_cycle', company)


def scheduled_credit_cycle(company=None):
    return run_companies('payment_recovery.credit.scheduler.scheduled_credit_cycle', company)


def scheduled_installment_cycle(company=None):
    return run_companies('payment_recovery.commitments.generation.scheduled_installment_cycle', company)


def scheduled_matching_cycle(company=None):
    return run_companies('payment_recovery.commitments.matching_scheduler.scheduled_matching_cycle', company)


def scheduled_forecast_cycle(company=None):
    return run_companies('payment_recovery.forecasting.scheduler.scheduled_forecast_cycle', company)


def scheduled_retention_cycle(company=None):
    return run_companies('payment_recovery.forecasting.retention.scheduled_retention_cycle', company)


def scheduled_communication_cycle(company=None):
    return run_companies('payment_recovery.communication.automation.scheduled_communication_cycle', company)
