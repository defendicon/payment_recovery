"""Internal assignment audit writer; callers own authorization and account locks.

The capability is bound to one Python object, never a serializable document flag.
This is a controller boundary, not protection against arbitrary server-side SQL.
"""

from contextvars import ContextVar

import frappe
from frappe.utils import now_datetime

AUTHORIZED_LOG = ContextVar("authorized_recovery_assignment_log", default=None)


def insert_assignment_log(values):
    """Stamp and insert an audit row within an exception-safe, object-bound scope."""
    document = frappe.get_doc({**values, "doctype": "Recovery Assignment Log"})
    document.assigned_by = frappe.session.user
    document.assigned_on = now_datetime()
    token = AUTHORIZED_LOG.set(
        (document, document.assigned_by, document.assigned_on)
    )
    try:
        return document.insert(ignore_permissions=True)
    finally:
        AUTHORIZED_LOG.reset(token)
