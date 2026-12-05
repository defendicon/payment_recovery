"""Execution-local scope memo for read-only analytics/forecast APIs, never a shared cache.

Only allowed account/company identities, account bindings and legacy-share presence
are memoized. Native source/document permissions
still execute. The context is discarded at return/error, and each new execution
observes current assignments, permissions and user enablement. Mutation services
must never opt into this context.
"""
from contextvars import ContextVar
from contextlib import contextmanager
from functools import wraps

ACCOUNT_SCOPE = ContextVar('analytics_read_account_scope', default=None)
IDENTITY_FACTS = ContextVar('analytics_read_identity_facts', default=None)
CUSTOMER_SCOPE = ContextVar('analytics_read_customer', default=None)


@contextmanager
def customer_read_scope(customer):
    """Narrow an opted-in read to its validated customer filter, never widen it.

    Native account/source checks still run. Isolate identity memos so a broader
    parent execution cannot lend an unrelated customer's binding to this read.
    """
    if ACCOUNT_SCOPE.get() is None:
        raise RuntimeError('Customer scope requires a read-only execution')
    parent = CUSTOMER_SCOPE.get()
    if parent and customer and parent != customer:
        raise ValueError('Cannot change an existing read customer scope')
    customer_token = CUSTOMER_SCOPE.set(customer or parent)
    account_token = ACCOUNT_SCOPE.set({})
    identity_token = IDENTITY_FACTS.set({})
    try:
        yield
    finally:
        IDENTITY_FACTS.reset(identity_token)
        ACCOUNT_SCOPE.reset(account_token)
        CUSTOMER_SCOPE.reset(customer_token)


def identity_fact(key, read):
    """Memoize scope identity/share facts only inside an opted-in read execution.

    Financial values and mutation callers must never use this helper. A fresh
    read execution observes revocations; nested executions restore their parent.
    """
    cache = IDENTITY_FACTS.get()
    if cache is None:
        return read()
    if key not in cache:
        cache[key] = read()
    return cache[key]


def scoped_read(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        token = ACCOUNT_SCOPE.set({})
        facts_token = IDENTITY_FACTS.set({})
        try:
            return function(*args, **kwargs)
        finally:
            IDENTITY_FACTS.reset(facts_token)
            ACCOUNT_SCOPE.reset(token)
    return wrapped
