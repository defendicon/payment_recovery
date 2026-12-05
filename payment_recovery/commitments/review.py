import hashlib
from payment_recovery.configuration.scope import company_endpoint
import frappe
from frappe.utils import now_datetime, today, getdate
from contextvars import ContextVar
from payment_recovery.commitments import service, generation, lifecycle
from payment_recovery.recovery import get_settings
from payment_recovery.security.policies import require_account

DT = "Recovery Financial Review"

def record(account, operation, reference, message, action=""):
    # Internal only; callers hold the recovery account lock.
    require_account(account, "approve_credit")
    key = hashlib.sha256(
        repr((account.name, operation, reference)).encode()
    ).hexdigest()
    existing = frappe.db.get_value(DT, {"review_key": key}, "name")
    values = dict(last_seen=now_datetime(), review_message=message,
                  suggested_action=action)
    if existing:
        doc = frappe.get_doc(DT, existing, for_update=True)
        if doc.recovery_account != account.name or doc.company != account.company or doc.customer != account.customer:
            frappe.throw("Review scope mismatch")
        if doc.review_message != message or doc.suggested_action != action:
            values.update(review_status="Open", acknowledged_by=None,
                          acknowledged_on=None, acknowledgement_reason=None)
        values["occurrences"] = int(doc.occurrences or 0) + 1
        doc.update(values)
        save_authorized(doc)
        return doc.name
    doc = frappe.get_doc(dict(doctype=DT, review_key=key,
        recovery_account=account.name, company=account.company,
        customer=account.customer, operation=operation, reference_name=reference,
        review_status="Open", first_seen=now_datetime(), occurrences=1, **values))
    save_authorized(doc)
    return doc.name

AUTHORIZED = ContextVar("financial_review_write", default=None)

def save_authorized(doc):
    token = AUTHORIZED.set(doc)
    try:
        if doc.is_new():
            doc.insert(ignore_permissions=True)
        else:
            doc.save(ignore_permissions=True)
    finally:
        AUTHORIZED.reset(token)

def capture_scheduler_review(account, results):
    if not get_settings().get("enable_financial_review"):
        return results
    for row in results.get("review", []):
        record(account, row["operation"], row["name"],
               "Matching or reconciliation requires review. Inspect the source record and rerun validation.")
    return results

def scan_account(account, settings):
    # No accounting or lifecycle changes. Approval remains independent.
    require_account(account, "approve_credit")
    if not settings.get("enable_financial_review"):
        frappe.throw("Financial review is disabled.")
    found = []
    parents = frappe.get_all("Recurring Payment Agreement", filters={
        "company": account.company, "customer": account.customer,
        "recovery_account": account.name,
        "agreement_status": ["in", ["Active", "Suspended"]]},
        pluck="name", limit_page_length=0)
    for name in parents:
        doc = frappe.get_doc("Recurring Payment Agreement", name)
        try:
            hist = generation.reconcile(doc)
            complete = (hist["generated_count"] == doc.scheduled_installments
                        and hist["generated_unpaid"] == service.ZERO
                        and hist["parent_reserved"] == service.ZERO
                        and not hist["cancelled_count"])
            action = ("Complete Agreement" if complete else
                      "Expire Agreement" if getdate(today()) > getdate(doc.end_date) else "")
            if not action:
                continue
            # Validate candidate using existing closure rules, not just counters.
            lifecycle.validate_agreement_action(account, doc, action, settings)
            found.append(record(account, "agreement_closure", name,
                                "Closure eligible at last scan; submit an independent lifecycle approval request.", action))
        except (frappe.ValidationError, frappe.PermissionError, frappe.DoesNotExistError):
            found.append(record(account, "agreement_closure", name,
                                "Agreement history or closure eligibility needs financial review."))
    # Only payments on/after earliest active commitment or agreement start,
    # not a scan of all historical receipts. A candidate is not proof of purpose.
    dates = frappe.get_all("Customer Payment Commitment", filters={
        "company": account.company, "recovery_account": account.name,
        "commitment_status": ["in", list(service.ACTIVE_STATUSES)]},
        pluck="commitment_date", limit_page_length=0)
    dates += frappe.get_all("Recurring Payment Agreement", filters={
        "company": account.company, "recovery_account": account.name,
        "agreement_status": ["in", ["Active", "Suspended"]]},
        pluck="start_date", limit_page_length=0)
    dates = [getdate(x) for x in dates if x]
    if dates:
        rows = frappe.db.sql("""
            SELECT p.name FROM `tabPayment Entry` p
            WHERE p.company=%s AND p.party=%s AND p.party_type='Customer'
            AND p.payment_type='Receive' AND p.docstatus=1
            AND p.paid_from=%s AND p.is_opening='No'
            AND p.posting_date BETWEEN %s AND %s
            AND NOT EXISTS (SELECT 1 FROM `tabRecovery Payment Instruction` i
                            WHERE i.payment_entry=p.name)
            AND NOT EXISTS (SELECT 1 FROM `tabRecovery Payment Allocation` a
                            WHERE a.payment_entry=p.name AND a.allocation_status='Active')
            AND NOT EXISTS (SELECT 1 FROM `tabRecovery Financial Review` r
                            WHERE r.recovery_account=%s AND r.operation='unassigned_payment'
                            AND r.reference_name=p.name)
            ORDER BY p.posting_date DESC, p.name DESC LIMIT 101
        """, (account.company, account.customer, settings.receivable_account,
              min(dates), today(), account.name), pluck=True)
        for name in rows[:100]:
            if frappe.has_permission("Payment Entry", "read", doc=name):
                found.append(record(account, "unassigned_payment", name,
                    "Receipt has no active recovery allocation or confirmed instruction. Verify purpose before matching."))
        return {"review_records": found, "payment_scan_truncated": len(rows)>100}
    return {"review_records": found, "payment_scan_truncated": False}

@frappe.whitelist(methods=["POST"])
@company_endpoint()
def scan(recovery_account, company=None):
    from payment_recovery.commitments import center
    settings, names = center.access(recovery_account)
    service.validate_feature_access(settings)
    if not recovery_account or names != [recovery_account]:
        frappe.throw("Select one recovery account.")
    account = frappe.get_doc(service.ACCOUNT, recovery_account, for_update=True)
    require_account(account, "approve_credit")
    return scan_account(account, settings)

@frappe.whitelist(methods=["POST"])
@company_endpoint()
def acknowledge(review, reason, company=None):
    from payment_recovery.commitments import center
    settings, names = center.access()
    service.validate_feature_access(settings)
    if not settings.get("enable_financial_review"):
        frappe.throw("Financial review is disabled.")
    initial = frappe.get_doc(DT, service.text(review, "review"))
    if initial.recovery_account not in names:
        frappe.throw("Access denied", frappe.PermissionError)
    account = frappe.get_doc(service.ACCOUNT, initial.recovery_account, for_update=True)
    require_account(account, "approve_credit")
    doc = frappe.get_doc(DT, initial.name, for_update=True)
    if (doc.company != settings.company or doc.company != account.company
        or doc.customer != account.customer or doc.recovery_account != account.name):
        frappe.throw("Review scope mismatch", frappe.PermissionError)
    if doc.review_status != "Open":
        frappe.throw("Review is already acknowledged")
    doc.update(dict(
        review_status="Acknowledged", acknowledged_by=frappe.session.user,
        acknowledged_on=now_datetime(), acknowledgement_reason=service.text(reason,"reason",maximum=1000)))
    save_authorized(doc)
    return {"status":"Acknowledged", "review":doc.name}
