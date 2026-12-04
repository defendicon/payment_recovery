"""Execution-local scope memo for read-only analytics, never a shared result cache.

Only allowed account identities are memoized. Native source/document permissions
still execute. The context is discarded at return/error, and each new execution
observes current assignments, permissions and user enablement. Mutation services
must never opt into this context.
"""
from contextvars import ContextVar
from functools import wraps

ACCOUNT_SCOPE = ContextVar('analytics_read_account_scope', default=None)


def scoped_read(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        token = ACCOUNT_SCOPE.set({})
        try:
            return function(*args, **kwargs)
        finally:
            ACCOUNT_SCOPE.reset(token)
    return wrapped
