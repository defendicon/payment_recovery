"""Sales-facing metadata and management current-state monitoring, never a bypass."""
import frappe
from frappe import _

from payment_recovery.enforcement import access, engine, exceptions


@frappe.whitelist(methods=['GET'])
def get_document_state(sales_doctype, sales_document):
    doc = exceptions.source(sales_doctype, sales_document)
    config = engine.read_policy(doc.company)
    mode = config[engine.FIELDS[doc.doctype]] if config else 'OFF'
    # Source-authorized actor sees only their own exception status, never another
    # requester's reasons or hidden credit balances/management decisions.
    rows = frappe.get_all(access.EXCEPTION, filters=dict(company=doc.company, customer=doc.customer,
        sales_doctype=doc.doctype, sales_document=doc.name, requested_by=frappe.session.user),
        fields=['name','status','valid_until','maximum_exposure'], order_by='creation desc', limit_page_length=20
        ) if frappe.db.table_exists(access.EXCEPTION) else []
    return dict(mode=mode, company=doc.company, currency=frappe.db.get_value('Company', doc.company, 'default_currency'),
                can_request=doc.docstatus == 0 and mode != 'OFF', requests=rows)


@frappe.whitelist(methods=['GET'])
def monitor_document(sales_doctype, sales_document):
    """Current stored exposure only; never simulate native submit side effects."""
    from payment_recovery.analytics.credit import verify_financial_sources, complete_sources
    from payment_recovery.configuration.scope import authorized_company
    from payment_recovery.security.policies import require
    from payment_recovery.customer360.ledger import fields_readable
    require('view_company_customers')
    require('view_audit')
    doc = exceptions.source(sales_doctype, sales_document)
    with authorized_company(doc.company):
        config = engine.read_policy(doc.company)
        if not config or config[engine.FIELDS[doc.doctype]] == 'OFF':
            return dict(status='DISABLED', company=doc.company)
        verify_financial_sources(doc.company, [doc.customer])
        for doctype, enabled, required in (
            ('Credit Limit Request', config.check_approved_limit or config.require_approved_limit,
             {'requested_limit','request_status','decided_on'}),
            ('Temporary Credit Request', config.check_approved_limit or config.require_approved_limit,
             {'additional_limit','permanent_approval','valid_from','valid_until','request_status'}),
            ('Credit Hold Request', config.check_credit_hold, {'requested_action','request_status','decided_on'}),
            ('Customer Payment Commitment', config.check_broken_promises,
             {'remaining_amount','promised_date','commitment_status','commitment_currency'}),
            ('Credit Risk Register', config.check_risk, {'severity','risk_status'}),
            ('Sales Invoice', config.check_overdue_invoices,
             {'outstanding_amount','party_account_currency','currency','conversion_rate','due_date'}),
        ):
            if enabled:
                if not fields_readable(doctype, required):
                    access.deny()
                complete_sources(doctype, dict(company=doc.company, customer=doc.customer), ['name'])
        # Native scope/field completeness above uses the request's consistent
        # snapshot. Read those same facts: a current locking read could otherwise
        # include newly committed sources never seen by the permission checks.
        # Actual sales enforcement retains current locking reads by default.
        facts, decision = engine.evaluate(doc, config, current=False)
        return dict(status='CURRENT_STORED_POSITION', company=doc.company, facts=facts, decision=decision,
            basis=_('Current stored exposure. A draft is not included until native submission; no submission is simulated.'))
