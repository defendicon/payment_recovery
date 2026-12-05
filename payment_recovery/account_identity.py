"""Recovery identity preflight and migration DDL; never rewrites existing keys."""
import hashlib
import json

import frappe
from frappe import _


DOCTYPE = 'Customer Recovery Account'
PAIR_INDEX = 'pr_account_company_customer_unique'


def new_recovery_key(company, customer):
    """Bounded, delimiter-safe identity for new accounts only."""
    encoded = json.dumps([company, customer], ensure_ascii=False, separators=(',', ':'))
    return 'pr-' + hashlib.sha256(encoded.encode('utf-8')).hexdigest()


def preflight():
    """Read-only counts, with no business identifiers in failure messages."""
    if not frappe.db.table_exists(DOCTYPE):
        return {'status': 'NO_TABLE', 'duplicate_pairs': 0, 'blank_identities': 0}
    duplicates = frappe.db.sql('''SELECT COUNT(*) FROM (
        SELECT 1 FROM `tabCustomer Recovery Account`
        GROUP BY company, customer HAVING COUNT(*) > 1
    ) AS duplicates''')[0][0]
    blanks = frappe.db.sql('''SELECT COUNT(*) FROM `tabCustomer Recovery Account`
        WHERE company IS NULL OR company = '' OR customer IS NULL OR customer = ''
        OR recovery_key IS NULL OR recovery_key = '' ''')[0][0]
    if duplicates or blanks:
        frappe.throw(_('Recovery identity migration blocked: {0} duplicate pairs and {1} incomplete identities. Review existing records; no automatic repair is performed.').format(duplicates, blanks))
    return {'status': 'VALID', 'duplicate_pairs': duplicates, 'blank_identities': blanks}


def inspect_constraint():
    rows = frappe.db.sql('''SELECT COLUMN_NAME AS column_name,
        NON_UNIQUE AS non_unique, SUB_PART AS prefix_length
        FROM information_schema.STATISTICS WHERE TABLE_SCHEMA = DATABASE()
        AND TABLE_NAME = 'tabCustomer Recovery Account' AND INDEX_NAME = %s
        ORDER BY SEQ_IN_INDEX''', (PAIR_INDEX,), as_dict=True)
    if not rows:
        return 'MISSING'
    return 'VALID' if (tuple(r.column_name for r in rows) == ('company', 'customer')
        and all(not r.non_unique and r.prefix_length is None for r in rows)) else 'MISMATCH'


def ensure_constraint():
    """Install/upgrade hook only: DDL commits; never call in business transactions."""
    preflight()
    status = inspect_constraint()
    if status == 'MISMATCH':
        frappe.throw(_('Recovery identity constraint definition mismatch.'))
    if status == 'MISSING':
        # Frappe v16 add_unique checks TABLE_CONSTRAINTS without TABLE_SCHEMA,
        # so another site's identically named constraint can suppress creation.
        # Inspection above is scoped to DATABASE(); identifiers here are fixed.
        frappe.db.commit()
        frappe.db.sql('''ALTER TABLE `tabCustomer Recovery Account`
            ADD UNIQUE `pr_account_company_customer_unique` (`company`, `customer`)''')
    if inspect_constraint() != 'VALID':
        frappe.throw(_('Recovery identity unique constraint could not be verified.'))
    return {'status': 'VALID'}
