from payment_recovery.forecasting.transactions import retry_job_transaction
from payment_recovery.configuration.jobs import bound_company_job
import frappe

from frappe.utils import today

from payment_recovery.commitments import (
    allocation,
    instructions,
    service,
)

from payment_recovery.recovery import get_settings

from payment_recovery.security.policies import require


def scheduler_identity(settings):

    user = settings.advanced_matching_scheduler_user

    if (
        not user
        or user in ("Administrator", "Guest")
        or not frappe.db.get_value(
            "User", user, "enabled"
        )
        or frappe.db.get_value(
            "User", user, "user_type"
        ) != "System User"
    ):

        frappe.throw(
            "Configure an eligible matching scheduler user."
        )

    return user


@retry_job_transaction
@bound_company_job('Customer Recovery Account', 'recovery_account')
def process_account(recovery_account, company=None):

    settings = get_settings()

    if not settings.enable_advanced_matching_scheduler:

        return {
            "status": "DISABLED"
        }

    allocation.validate_feature(settings)

    actor = scheduler_identity(settings)

    original_user = frappe.session.user

    try:

        frappe.set_user(actor)

        require("manage_automation")

        account = allocation.authorize_account(
            recovery_account,
            settings,
            lock=True,
        )

        results = {
            "status": "SUCCESS",
            "account": account.name,
            "reconciled": [],
            "instructions": [],
            "matched": [],
            "statuses": [],
            "review": [],
        }

        from payment_recovery.commitments import review

        def attempt(category, name, callback):

            point = "advanced_matching_operation"

            frappe.db.savepoint(point)

            try:

                result = callback()

                results[category].append({
                    "name": name,
                    "result": result,
                })

                if result.get("status") == "REVIEW_REQUIRED" or (
                    category == "matched" and result.get("review")
                ):

                    results["review"].append({
                        "name": name,
                        "operation": category,
                        "reason": result.get(
                            "review",
                            result.get("reason"),
                        ),
                    })

                return result

            except (
                frappe.ValidationError,
                frappe.PermissionError,
                frappe.DoesNotExistError,
            ) as error:

                frappe.db.rollback(
                    save_point=point
                )

                results["review"].append({
                    "name": name,
                    "operation": category,
                    "reason": str(error),
                })

                return None

        payments = frappe.db.sql(
            """
            SELECT DISTINCT payment_entry
            FROM `tabRecovery Payment Allocation`
            WHERE company = %s
              AND customer = %s
              AND allocation_status = 'Active'
            ORDER BY payment_entry
            """,
            (
                account.company,
                account.customer,
            ),
            pluck=True,
        )

        for name in payments:

            attempt(
                "reconciled",
                name,
                lambda name=name:
                    allocation.reconcile_payment(name),
            )

        # Do not allocate new payments when existing
        # financial records require reconciliation.

        if results["review"]:

            results["status"] = "REVIEW_REQUIRED"

            return review.capture_scheduler_review(account, results)

        if settings.enable_payment_instructions:

            names = frappe.get_all(
                instructions.DT,
                filters={
                    "recovery_account": account.name,
                    "instruction_status": "Active",
                },
                pluck="name",
                order_by="confirmed_on asc, name asc",
            )

            for name in names:

                attempt(
                    "instructions",
                    name,
                    lambda name=name:
                        instructions.process_instruction(name),
                )

        if settings.enable_auto_invoice_matching:

            candidates = frappe.db.sql(
                """
                SELECT DISTINCT
                    p.name,
                    p.posting_date,
                    p.creation
                FROM `tabPayment Entry` p

                JOIN `tabPayment Entry Reference` r
                    ON r.parent = p.name
                    AND r.parenttype = 'Payment Entry'
                    AND r.reference_doctype = 'Sales Invoice'

                JOIN `tabCustomer Payment Commitment` c
                    ON c.purpose_invoice = r.reference_name
                    AND c.customer = p.party
                    AND c.company = p.company

                WHERE p.company = %s
                    AND p.party = %s
                    AND p.party_type = 'Customer'
                    AND p.payment_type = 'Receive'
                    AND p.docstatus = 1
                    AND p.is_opening = 'No'
                    AND p.paid_from = %s
                    AND p.posting_date <= %s

                    AND c.recovery_account = %s
                    AND c.commitment_status IN %s
                    AND c.purpose_code IN %s

                    AND NOT EXISTS (
                        SELECT 1
                        FROM `tabRecovery Payment Instruction` i
                        WHERE i.payment_entry = p.name
                    )

                ORDER BY
                    p.posting_date,
                    p.creation,
                    p.name
                """,
                (
                    account.company,
                    account.customer,
                    settings.receivable_account,
                    today(),
                    account.name,
                    tuple(service.ACTIVE_STATUSES),
                    tuple(service.INVOICE_PURPOSES),
                ),
                as_dict=True,
            )

            for row in candidates:

                attempt(
                    "matched",
                    row.name,
                    lambda name=row.name:
                        allocation.match_invoice_payment(name),
                )

        if settings.enable_commitment_status_sync:

            names = frappe.get_all(
                allocation.COMMITMENT,
                filters={
                    "recovery_account": account.name,
                    "commitment_status": [
                        "in", allocation.MATCHABLE
                    ],
                },
                pluck="name",
                order_by="promised_date asc, name asc",
            )

            for name in names:

                attempt(
                    "statuses",
                    name,
                    lambda name=name:
                        allocation.refresh_commitment_status(name),
                )

        if results["review"]:

            results["status"] = "REVIEW_REQUIRED"

        review.capture_scheduler_review(account, results)
        if not settings.get("enable_financial_review"):
            return results

        point = "advanced_review_scan"
        frappe.db.savepoint(point)
        try:
            results["review_scan"] = review.scan_account(account, settings)
        except (frappe.ValidationError, frappe.PermissionError, frappe.DoesNotExistError):
            frappe.db.rollback(save_point=point)
            review.record(account, "review_scan", account.name,
                          "Financial review scan could not finish; rerun it manually.")
            results["status"] = "REVIEW_REQUIRED"
        return results

    finally:

        frappe.set_user(original_user)


def scheduled_matching_cycle():

    settings = get_settings()

    if not settings.enable_advanced_matching_scheduler:

        return

    allocation.validate_feature(settings)

    scheduler_identity(settings)

    accounts = frappe.db.sql(
        """
        SELECT DISTINCT a.name
        FROM `tabCustomer Recovery Account` a
        WHERE a.company = %s

          AND (
              EXISTS (
                  SELECT 1
                  FROM `tabCustomer Payment Commitment` c
                  WHERE c.recovery_account = a.name
                  AND c.commitment_status IN %s
              )

              OR EXISTS (
                  SELECT 1
                  FROM `tabRecovery Payment Instruction` i
                  WHERE i.recovery_account = a.name
                  AND i.instruction_status = 'Active'
              )

              OR EXISTS (
                  SELECT 1
                  FROM `tabRecovery Payment Allocation` r
                  WHERE r.company = a.company
                  AND r.customer = a.customer
                  AND r.allocation_status = 'Active'
              )
          )

        ORDER BY a.name
        """,
        (
            settings.company,
            allocation.MATCHABLE,
        ),
        pluck=True,
    )

    for name in accounts:

        frappe.enqueue(
            "payment_recovery.commitments.matching_scheduler."
            "process_account",
            queue="default",
            recovery_account=name,
            company=settings.company,
            job_id=f"payment-recovery-matching-{name}",
            deduplicate=True,
            enqueue_after_commit=True,
        )
