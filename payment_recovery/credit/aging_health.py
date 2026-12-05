"""Durable assessment health, independent of retained risk detection evidence.

No balances, error bodies or transport data are copied here. A failed stage writes
company health only after its owner rolled back; success/customer health and risk
changes commit together. Missing health fails closed until a verified assessment.
"""
from contextvars import ContextVar
from hashlib import sha256
import json

import frappe
from frappe.model.document import Document
from frappe.utils import get_datetime

from payment_recovery.configuration.scope import permitted_companies
from payment_recovery.credit import access

DT = 'Recovery Aging Health'
AUTHORIZED = ContextVar('recovery_aging_health_document', default=None)
STATES = frozenset(('VERIFIED', 'REVIEW', 'FAILED', 'EXCLUDED', 'COMPLETED'))


def identity(company, customer=''):
    value = json.dumps([company, customer or ''], ensure_ascii=False, separators=(',', ':'))
    return sha256(value.encode()).hexdigest()


class AgingHealth(Document):
    def autoname(self):
        self.name = identity(self.company, self.customer)

    def before_validate(self):
        self.validate()

    def before_insert(self):
        self.validate()

    def validate(self):
        if AUTHORIZED.get() is not self:
            access.deny_access()
        if self.assessment_scope == 'Company':
            # Native Link defaults may select the actor's sole Customer. A
            # company-run record must never inherit that customer implicitly.
            self.customer = None
            if self.assessment_status not in ('COMPLETED', 'FAILED'):
                access.deny_access()
        elif self.assessment_scope != 'Customer' or not self.customer:
            access.deny_access()
        if (self.name != identity(self.company, self.customer)
                or self.assessment_status not in STATES or not self.assessed_on):
            access.deny_access()
        old = self.get_doc_before_save()
        if old and (old.company, old.customer or '') != (self.company, self.customer or ''):
            access.deny_access()

    def before_change(self):
        access.deny_access()

    def on_trash(self):
        access.deny_access()

    def before_rename(self, *args, **kwargs):
        access.deny_access()


def record(company, customer, status, timestamp, *, error_type=None):
    """Internal named automation service; caller owns the transaction/credit lock."""
    from payment_recovery.recovery import get_settings
    from payment_recovery.security.policies import require
    from payment_recovery.credit.alerts import get_management_recipient
    settings = get_settings()
    require('manage_automation')
    if company != settings.company or frappe.session.user != get_management_recipient(settings):
        access.deny_access()
    if customer and not frappe.has_permission('Customer', 'read', doc=customer, ignore_share_permissions=True):
        access.deny_access()
    name = identity(company, customer)
    exists = frappe.db.exists(DT, name)
    doc = frappe.get_doc(DT, name, for_update=True) if exists else frappe.get_doc(
        dict(doctype=DT, name=name, company=company, customer=customer or None,
             assessment_scope='Customer' if customer else 'Company'))
    if (doc.company, doc.customer or '') != (company, customer or ''):
        access.deny_access()
    doc.assessment_status = status
    doc.assessed_on = timestamp
    doc.error_type = error_type or ''
    doc.verified_on = timestamp if status == 'VERIFIED' else None
    token = AUTHORIZED.set(doc)
    try:
        if exists:
            doc.save(ignore_permissions=True)
        else:
            doc.insert(ignore_permissions=True)
    finally:
        AUTHORIZED.reset(token)


def annotate(rows):
    """Attach health to already-authorized risk rows, never broaden their scope."""
    result = [dict(row) for row in rows]
    keys = {identity(row['company'], row['customer']) for row in result}
    keys.update(identity(row['company']) for row in result)
    health = {}
    if keys and frappe.db.table_exists(DT):
        health = {row.name: row for row in frappe.get_all(DT,
            filters={'name': ['in', sorted(keys)]},
            fields=['name', 'company', 'customer', 'assessment_scope', 'assessment_status', 'assessed_on', 'verified_on'], limit_page_length=0)}
    for row in result:
        company_run = health.get(identity(row['company']))
        customer = health.get(identity(row['company'], row['customer']))
        verified = False
        if (company_run and company_run.company == row['company']
                and company_run.assessment_scope == 'Company' and not company_run.customer
                and company_run.assessment_status == 'COMPLETED' and customer
                and (customer.company, customer.customer, customer.assessment_scope)
                    == (row['company'], row['customer'], 'Customer')
                and customer.assessment_status == 'VERIFIED' and customer.verified_on
                and row.get('last_detected_on')):
            verified = (get_datetime(customer.verified_on) >= get_datetime(row['last_detected_on'])
                        and get_datetime(customer.verified_on) >= get_datetime(company_run.assessed_on))
        row['assessment_health'] = 'VERIFIED' if verified else 'UNVERIFIED'
    return result


def permission(doc, user=None, ptype=None, permission_type=None, **kwargs):
    user = user or frappe.session.user
    access.reject_legacy_shares(DT, user)
    if ((ptype or permission_type or 'read') not in ('read', 'select', 'report')
            or doc.company not in permitted_companies(user, capability='view_company_customers')
            or not doc.customer or doc.name != identity(doc.company, doc.customer)
            or not frappe.has_permission('Customer', 'read', doc=doc.customer,
                user=user, ignore_share_permissions=True)):
        access.deny_access()
    return True


def query(user=None):
    user = user or frappe.session.user
    access.reject_legacy_shares(DT, user)
    companies = permitted_companies(user, capability='view_company_customers')
    if not companies:
        return '1=0'
    rows = frappe.get_all(DT, filters={'company': ['in', companies], 'customer': ['is', 'set']},
                          fields=['name', 'company', 'customer'], limit_page_length=5001)
    if len(rows) > 5000:
        frappe.throw(frappe._('Aging health source limit exceeded. Review the authorized company scope.'))
    names = [row.name for row in rows if row.name == identity(row.company, row.customer)
             and frappe.has_permission('Customer', 'read', doc=row.customer,
                user=user, ignore_share_permissions=True)]
    return ('`tabRecovery Aging Health`.name IN ('+', '.join(frappe.db.escape(name) for name in names)+')'
            if names else '1=0')
