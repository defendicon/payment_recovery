"""Rejection evidence after the sales transaction has completely rolled back.

An independent connection may insert ONLY a bounded immutable decision row. It
never swaps frappe.local.db, commits the sales connection, writes ERP/settings
tables, or runs in a savepoint rollback. Normal HTTP/RQ transaction owners trigger
this through Frappe's supported after_rollback callback. A DB outage leaves a
sanitized durable application log and must be monitored operationally.
"""
from functools import partial
from uuid import uuid4

import frappe

COLUMNS = ('company','customer','sales_doctype','sales_document','policy','mode','outcome',
           'reason_codes','currency','exposure','approved_limit','exception','actor',
           'decided_on','policy_hash','action','has_approved_limit')


def rejection_after_rollback(values):
    row = {key: values.get(key) for key in COLUMNS}
    row.update(name=uuid4().hex)
    frappe.db.after_rollback.add(partial(_persist, row))


def _persist(row):
    from frappe.database import get_db
    audit_db = None
    try:
        source = frappe.db
        audit_db = get_db(socket=source.socket, host=source.host, user=source.user,
            password=source.password, port=source.port, cur_db_name=source.cur_db_name)
        keys = ('name', *COLUMNS, 'creation','modified','owner','modified_by','docstatus','idx')
        timestamp = row['decided_on']
        values = [row.get(key) for key in ('name', *COLUMNS)] + [timestamp,timestamp,row['actor'],row['actor'],0,0]
        audit_db.sql('INSERT INTO `tabRecovery Sales Decision` (' + ','.join('`'+k+'`' for k in keys)
            + ') VALUES (' + ','.join(['%s'] * len(keys)) + ')', values)
        audit_db.commit()
    except Exception as exc:
        # Preserve original business rejection; never serialize SQL/credentials or
        # monetary/customer data into error output during an infrastructure failure.
        frappe.logger('recovery_sales', allow_site=True).error(
            'SALES_REJECTION_AUDIT_FAILED decision=%s error_type=%s', row['name'], type(exc).__name__)
    finally:
        if audit_db:
            try:
                audit_db.close()
            except Exception as exc:
                frappe.logger('recovery_sales', allow_site=True).error(
                    'SALES_REJECTION_AUDIT_CLOSE_FAILED decision=%s error_type=%s', row['name'], type(exc).__name__)
