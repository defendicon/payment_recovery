"""Bounded retries at scheduler transaction boundaries only.

Interactive services must propagate conflicts to the request owner. Never use
this decorator inside a larger transaction: rollback discards the whole unit.
"""
from functools import wraps
from time import sleep

import frappe


def retry_job_transaction(function):
    @wraps(function)
    def run(*args, **kwargs):
        for attempt in range(3):
            try:
                return function(*args, **kwargs)
            except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
                frappe.db.rollback()
                if attempt == 2:
                    raise
                sleep(0.1 * (attempt + 1))
    return run
