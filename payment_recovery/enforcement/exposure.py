"""Trusted current source reads for a serialized sales transaction.

Caller locks Customer before ERPNext writes. Locking reads intentionally avoid
an earlier REPEATABLE READ snapshot. This adapter returns no data to an API and
does not depend on recovery account membership or the sales user's finance roles.
No commits, ERP writes, settings writes or process-global isolation changes.
"""
import frappe
from frappe import _

from payment_recovery.enforcement import policy

MAX_ROWS = 10000


def bounded(query, values, *, current=True):
    rows = frappe.db.sql(query + ' LIMIT 10001' + (' FOR UPDATE' if current else ''), values, as_dict=True)
    if len(rows) > MAX_ROWS:
        frappe.throw(_('Sales credit source limit exceeded. Ask management to review this customer.'))
    return rows


def lock_customer(customer):
    if not frappe.db.sql('SELECT name FROM `tabCustomer` WHERE name=%s FOR UPDATE', (customer,)):
        frappe.throw(_('Customer not found.'))


def current_exposure(customer, company, *, current=True):
    """Sales decisions require Customer held; monitoring uses its authorized snapshot."""
    values = (customer, company)
    ledger = bounded('''SELECT name,debit,credit FROM `tabGL Entry`
        WHERE party_type='Customer' AND party=%s AND company=%s AND is_cancelled=0
        ORDER BY name''', values, current=current)
    orders = bounded('''SELECT name,base_grand_total,per_billed FROM `tabSales Order`
        WHERE customer=%s AND company=%s AND docstatus=1 AND per_billed<100
        AND status!='Closed' ORDER BY name''', values, current=current)
    items = bounded('''SELECT i.name,i.amount,d.base_net_total,d.base_grand_total,d.currency
        FROM `tabDelivery Note Item` i INNER JOIN `tabDelivery Note` d ON d.name=i.parent
        WHERE d.customer=%s AND d.company=%s AND d.docstatus=1
        AND d.status NOT IN ('Closed','Stopped') AND i.parenttype='Delivery Note'
        AND COALESCE(i.against_sales_order,'')='' AND COALESCE(i.against_sales_invoice,'')=''
        ORDER BY d.name,i.name''', values, current=current)
    billed = []
    if items:
        currency = frappe.db.get_value('Company', company, 'default_currency')
        if any(row.currency != currency for row in items):
            # Installed native helper compares document-currency item amounts to
            # company totals. Do not silently certify that mixed-currency ratio.
            frappe.throw(_('Foreign currency standalone deliveries require management review before sales enforcement.'))
        names = [row.name for row in items]
        placeholders = ','.join(['%s'] * len(names))
        billed = bounded('''SELECT i.name,i.dn_detail,i.amount,s.currency FROM `tabSales Invoice Item` i
            INNER JOIN `tabSales Invoice` s ON s.name=i.parent
            WHERE i.docstatus=1 AND i.parenttype='Sales Invoice'
            AND s.docstatus=1 AND s.customer=%s AND s.company=%s
            AND i.dn_detail IN (''' + placeholders + ') ORDER BY s.name,i.name', (*values, *names), current=current)
        if any(row.currency != currency for row in billed):
            frappe.throw(_('Foreign currency delivery billing requires management review before sales enforcement.'))
    try:
        return policy.exposure(ledger, orders, items, billed)
    except ValueError as exc:
        frappe.throw(_(str(exc)))
