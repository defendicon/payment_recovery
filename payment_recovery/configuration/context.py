"""Execution-local company identity; callers must authorize before entering.

This context selects a company, never a user or permission bypass. Native scope
checks remain mandatory. Native read scopes and settings resolution use it. Queued work
must pass an explicit company argument: context is not durable job configuration.
"""
from contextlib import contextmanager
from contextvars import ContextVar

from payment_recovery.configuration.policy import resolve_company

_COMPANY = ContextVar('payment_recovery_company', default=None)


def current_company():
    return _COMPANY.get()


@contextmanager
def company_context(company):
    selected = resolve_company(company, context=current_company())
    token = _COMPANY.set(selected)
    try:
        yield selected
    finally:
        _COMPANY.reset(token)
