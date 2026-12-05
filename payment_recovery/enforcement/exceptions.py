"""One saved sales document, one submission, bounded approved exposure and expiry."""
import hashlib
import json

import frappe
from frappe import _
from frappe.utils import date_diff, getdate, now_datetime, today

from payment_recovery.credit.approval import validate_reason
from payment_recovery.enforcement import access, policy
from payment_recovery.enforcement.documents import insert_evidence
from payment_recovery.enforcement.exposure import bounded, lock_customer
from payment_recovery.security.policies import require

HEADER = ('company','customer','currency','conversion_rate','grand_total','base_grand_total',
          'net_total','base_net_total','discount_amount','additional_discount_percentage',
          'is_return','return_against','is_pos','base_paid_amount','base_write_off_amount')
ITEM = ('item_code','qty','stock_qty','rate','amount','base_amount','discount_percentage',
        'warehouse','sales_order','so_detail','against_sales_order','delivery_note','dn_detail',
        'against_sales_invoice','si_detail')
TAX = ('charge_type','account_head','rate','tax_amount','base_tax_amount',
       'included_in_print_rate','row_id')


def fingerprint(doc):
    # Native save/reload changes integer/float representations and empty numeric
    # defaults. Compare semantic numbers while retaining every actual amount.
    text = {'company','customer','currency','return_against','item_code','warehouse',
            'sales_order','so_detail','against_sales_order','delivery_note','dn_detail',
            'against_sales_invoice','si_detail','charge_type','account_head'}
    def values(row, fields):
        return {key: (row.get(key) or '') if key in text else
                format(policy.number(row.get(key)).normalize(), 'f') for key in fields}
    data = values(doc, HEADER)
    data['items'] = [values(row, ITEM) for row in doc.get('items', [])]
    data['taxes'] = [values(row, TAX) for row in doc.get('taxes', [])]
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def source(doctype, name, *, write=False, current=False):
    if doctype not in policy.DOCUMENTS:
        access.deny()
    if frappe.session.user == 'Guest' or not frappe.db.get_value('User', frappe.session.user, 'enabled'):
        access.deny()
    if current:
        # Request/review occurs after locking Customer. Earlier permission reads
        # may have established an old snapshot, so parent AND children are read
        # with current locks before fingerprinting a live sales draft.
        rows = frappe.db.sql(f'SELECT * FROM `tab{doctype}` WHERE name=%s FOR UPDATE', (name,), as_dict=True)
        if not rows:
            access.deny()
        values = dict(rows[0], doctype=doctype)
        for field in frappe.get_meta(doctype).get_table_fields():
            values[field.fieldname] = bounded('SELECT * FROM `tab' + field.options +
                '` WHERE parent=%s AND parenttype=%s AND parentfield=%s ORDER BY idx,name',
                (name, doctype, field.fieldname))
        doc = frappe.get_doc(values)
    else:
        doc = frappe.get_doc(doctype, name)
    if not frappe.has_permission(doctype, 'write' if write else 'read', doc=doc, ignore_share_permissions=True):
        access.deny()
    if not frappe.has_permission('Company', 'read', doc=doc.company, ignore_share_permissions=True):
        access.deny()
    if not frappe.has_permission('Customer', 'read', doc=doc.customer, ignore_share_permissions=True):
        access.deny()
    return doc


@frappe.whitelist(methods=['POST'])
def request_exception(sales_doctype, sales_document, maximum_exposure, valid_until, reason):
    from payment_recovery.enforcement.engine import read_policy, policy_hash
    doc = source(sales_doctype, sales_document, write=True)
    lock_customer(doc.customer)
    doc = source(sales_doctype, sales_document, write=True, current=True)
    config = read_policy(doc.company)
    if doc.docstatus != 0 or not config:
        frappe.throw(_('Save a draft under a configured sales policy before requesting an exception.'))
    reason = validate_reason(reason)
    try:
        maximum = policy.money(maximum_exposure)
        end = getdate(valid_until)
        if maximum <= 0 or end < getdate(today()) or date_diff(end, today()) > 30:
            raise ValueError('Use positive maximum exposure and an expiry within 30 days.')
    except (ValueError, TypeError):
        frappe.throw(_('Use positive maximum exposure and an expiry within 30 days.'))
    row = insert_evidence(access.EXCEPTION, dict(company=doc.company, customer=doc.customer,
        sales_doctype=doc.doctype, sales_document=doc.name, currency=frappe.db.get_value(
            'Company', doc.company, 'default_currency'), maximum_exposure=maximum,
        valid_until=end, request_reason=reason, requested_by=frappe.session.user,
        requested_on=now_datetime(), document_hash=fingerprint(doc),
        policy_hash=policy_hash(config), status='Pending'))
    return dict(exception=row.name, status=row.status)


@frappe.whitelist(methods=['POST'])
def review_exception(exception, decision, reason):
    require('approve_credit')
    if decision not in ('Approved', 'Rejected'):
        frappe.throw(_('Choose Approved or Rejected.'))
    row = frappe.get_doc(access.EXCEPTION, exception)
    if not access.source_allowed(row):
        access.deny()
    doc = source(row.sales_doctype, row.sales_document)
    lock_customer(doc.customer)
    doc = source(row.sales_doctype, row.sales_document, current=True)
    # Current locked record; a prior snapshot cannot approve a consumed request.
    rows = frappe.db.sql('SELECT * FROM `tabRecovery Sales Exception` WHERE name=%s FOR UPDATE',
        (exception,), as_dict=True)
    row = rows[0]
    if row.status != 'Pending' or row.requested_by == frappe.session.user:
        frappe.throw(_('A different authorized manager must review a pending exception.'))
    from payment_recovery.enforcement.engine import read_policy, policy_hash
    config = read_policy(doc.company)
    if (doc.docstatus != 0 or fingerprint(doc) != row.document_hash
            or getdate(row.valid_until) < getdate(today()) or not config
            or row.policy_hash != policy_hash(config)):
        frappe.throw(_('The sales draft changed or the request expired. Request a new exception.'))
    reason = validate_reason(reason)
    frappe.db.set_value(access.EXCEPTION, row.name, dict(status=decision,
        decided_by=frappe.session.user, decided_on=now_datetime(), decision_reason=reason))
    return dict(exception=row.name, status=decision)


def approved_exception(doc, exposure, config):
    from payment_recovery.enforcement.engine import policy_hash
    from payment_recovery.security.policies import can
    rows = bounded('''SELECT name,document_hash,maximum_exposure,valid_until,currency,
        requested_by,decided_by,policy_hash FROM `tabRecovery Sales Exception`
        WHERE sales_doctype=%s AND sales_document=%s AND company=%s AND customer=%s
        AND status='Approved' ORDER BY creation,name''',
        (doc.doctype, doc.name, doc.company, doc.customer))
    digest = fingerprint(doc)
    currency = frappe.db.get_value('Company', doc.company, 'default_currency')
    for row in rows:
        if (row.document_hash == digest and row.currency == currency
                and row.policy_hash == policy_hash(config)
                and row.decided_by and row.decided_by != row.requested_by
                and can('approve_credit', row.decided_by)
                and access.company_allowed(doc.company, row.decided_by)
                and frappe.has_permission('Customer','read',doc=doc.customer,
                    user=row.decided_by,ignore_share_permissions=True)
                and getdate(row.valid_until) >= getdate(today())
                and policy.number(exposure) <= policy.number(row.maximum_exposure)):
            # Same sales transaction: a later native failure restores approval.
            frappe.db.set_value(access.EXCEPTION, row.name,
                dict(status='Used', used_on=now_datetime()), update_modified=True)
            return row.name
    return None
