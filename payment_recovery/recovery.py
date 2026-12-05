import frappe
from frappe.utils import flt, today, now_datetime


def get_settings(company=None):
    # Internal settings selection is not authorization. Native/API/service
    # boundaries must still check capabilities, company/customer and references.
    from payment_recovery.configuration.registry import read_settings
    settings = read_settings(company)

    if not settings.company or not settings.receivable_account:
        frappe.throw("Configure Payment Recovery Settings first.")

    account = frappe.db.get_value(
        "Account",
        settings.receivable_account,
        ["company", "account_type", "is_group"],
        as_dict=True,
    )

    if (
        not account
        or account.company != settings.company
        or account.account_type != "Receivable"
        or account.is_group
    ):
        frappe.throw("Invalid recovery receivable account.")

    if flt(settings.minimum_balance) < 0:
        frappe.throw("Minimum balance cannot be negative.")

    if (
        settings.default_interval < 1
        or settings.high_priority_interval < 1
    ):
        frappe.throw("Follow-up interval must be at least one day.")

    return settings


def get_customer_balances(settings):

    return frappe.db.sql("""
        SELECT
            p.party AS customer,
            c.customer_name,
            c.account_manager,
            c.is_internal_customer,
            c.disabled,
            ROUND(SUM(p.amount), 2) AS outstanding
        FROM `tabPayment Ledger Entry` p
        INNER JOIN `tabCustomer` c
            ON c.name = p.party
        WHERE p.company = %s
            AND p.account = %s
            AND p.party_type = 'Customer'
            AND p.delinked = 0
            AND p.posting_date <= %s
        GROUP BY
            p.party,
            c.customer_name,
            c.account_manager,
            c.is_internal_customer,
            c.disabled
        ORDER BY outstanding DESC
    """, (
        settings.company,
        settings.receivable_account,
        today(),
    ), as_dict=True)



def get_customer_balance(settings, customer, lock=False):

    if not lock:

        return next(
            (
                row for row in get_customer_balances(settings)
                if row.customer == customer
            ),
            None,
        )

    from decimal import Decimal, ROUND_HALF_UP

    rows = frappe.db.sql(
        "SELECT amount "
        "FROM `tabPayment Ledger Entry` "
        "FORCE INDEX (`party`) "
        "WHERE party = %s "
        "AND company = %s "
        "AND account = %s "
        "AND party_type = 'Customer' "
        "AND delinked = 0 "
        "AND posting_date <= %s "
        "LOCK IN SHARE MODE",
        (
            customer,
            settings.company,
            settings.receivable_account,
            today(),
        ),
        as_dict=True,
    )

    if not rows:
        return None

    customers = frappe.db.sql(
        "SELECT name AS customer, customer_name, "
        "account_manager, is_internal_customer, disabled "
        "FROM `tabCustomer` "
        "WHERE name = %s "
        "LOCK IN SHARE MODE",
        (customer,),
        as_dict=True,
    )

    if not customers:
        return None

    result = customers[0]

    result.outstanding = sum(
        (
            Decimal(str(row.amount or 0))
            for row in rows
        ),
        Decimal("0"),
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    return result


def get_exclusion_reason(customer, settings):

    excluded = {
        x.strip()
        for x in (settings.excluded_customers or "").splitlines()
        if x.strip()
    }

    if customer.customer in excluded:
        return "Manually excluded customer"

    if (
        settings.exclude_employees
        and customer.customer.startswith("HR-EMP-")
    ):
        return "Employee customer"

    if (
        settings.exclude_internal
        and customer.is_internal_customer
    ):
        return "Internal customer"

    return None


def get_last_payment(customer, settings):

    return frappe.db.get_value(
        "Payment Entry",
        {
            "company": settings.company,
            "party_type": "Customer",
            "party": customer,
            "payment_type": "Receive",
            "docstatus": 1,
            "is_opening": "No",
            "paid_from": settings.receivable_account,
            "posting_date": ["<=", today()],
        },
        ["posting_date", "base_received_amount"],
        order_by="posting_date desc, creation desc",
        as_dict=True,
    )


def get_gross_overdue(customer, settings):

    result = frappe.db.sql("""
        SELECT COALESCE(SUM(outstanding_amount), 0)
        FROM `tabSales Invoice`
        WHERE company = %s
            AND customer = %s
            AND debit_to = %s
            AND docstatus = 1
            AND outstanding_amount > 0
            AND posting_date <= %s
            AND due_date < %s
    """, (
        settings.company,
        customer,
        settings.receivable_account,
        today(),
        today(),
    ))

    return flt(result[0][0], 2)


def sync_customer_balances(dry_run=True):

    if dry_run not in (True, False):
        frappe.throw("dry_run must be a boolean.")

    settings = get_settings()

    balances = get_customer_balances(settings)

    existing = frappe.get_all(
        "Customer Recovery Account",
        filters={"company": settings.company},
        fields=[
            "name",
            "customer",
            "recovery_status",
            "outstanding_balance",
        ],
        limit_page_length=0,
    )

    existing_map = {}

    for row in existing:
        if row.customer in existing_map:
            frappe.throw(
                "Duplicate recovery account found for "
                + row.customer
            )

        existing_map[row.customer] = row

    summary = {
        "mode": "DRY RUN" if dry_run else "APPLY",
        "created": 0,
        "updated": 0,
        "settled": 0,
        "unchanged": 0,
        "excluded": 0,
        "below_minimum": 0,
        "review_required": 0,
        "eligible_customers": 0,
        "eligible_balance": 0,
        "details": [],
    }

    seen = set()

    for row in balances:

        customer = row.customer
        seen.add(customer)

        outstanding = flt(row.outstanding, 2)
        current = existing_map.get(customer)

        exclusion = get_exclusion_reason(
            row, settings
        )

        if exclusion:
            summary["excluded"] += 1

        elif outstanding > 0.01:

            if outstanding < flt(settings.minimum_balance):
                summary["below_minimum"] += 1

            elif not current or current.recovery_status not in (
                "On Hold", "Excluded"
            ):
                summary["eligible_customers"] += 1
                summary["eligible_balance"] += outstanding

        if not current:

            if exclusion or outstanding <= 0.01:
                continue

            if outstanding < flt(settings.minimum_balance):
                continue

        payment = get_last_payment(customer, settings)

        values = {
            "customer_name": row.customer_name,
            "outstanding_balance": outstanding,
            "invoice_overdue": get_gross_overdue(
                customer, settings
            ),
            "last_payment_date": (
                payment.posting_date
                if payment else None
            ),
            "last_payment_amount": (
                flt(payment.base_received_amount, 2)
                if payment else 0
            ),
        }

        if current:

            doc = frappe.get_doc(
                "Customer Recovery Account",
                current.name,
            )

            old_status = doc.recovery_status
            new_status = old_status

            if exclusion:
                new_status = "Excluded"

            elif old_status in ("On Hold", "Excluded"):
                new_status = old_status

            elif outstanding <= 0.01:
                new_status = "Settled"

            elif old_status == "Settled":
                new_status = "Active"

            values["recovery_status"] = new_status

            if (
                old_status == "Settled"
                and new_status == "Active"
            ):
                values["next_followup_date"] = today()

            changes = {}

            for key, value in values.items():

                old = doc.get(key)

                if key == "last_payment_date":
                    old = str(old) if old else None
                    value = str(value) if value else None

                if old != value:
                    changes[key] = value

            if not changes:
                summary["unchanged"] += 1
                continue

            if (
                new_status == "Settled"
                and old_status != "Settled"
            ):
                summary["settled"] += 1
                action = "SETTLE"
            else:
                summary["updated"] += 1
                action = "UPDATE"

            summary["details"].append({
                "action": action,
                "customer": row.customer_name,
                "old_balance": flt(
                    current.outstanding_balance, 2
                ),
                "new_balance": outstanding,
                "status": new_status,
            })

            if not dry_run:
                doc.update(changes)
                doc.last_sync = now_datetime()
                doc.save(ignore_permissions=True)

        else:

            high_priority = (
                outstanding >=
                flt(settings.high_priority_balance)
            )

            values.update({
                "doctype": "Customer Recovery Account",
                "company": settings.company,
                "customer": customer,
                "recovery_status": "Active",
                "assigned_user": (
                    row.account_manager
                    or settings.default_recovery_user
                    or None
                ),
                "priority": (
                    "High" if high_priority else "Normal"
                ),
                "followup_interval": (
                    settings.high_priority_interval
                    if high_priority
                    else settings.default_interval
                ),
                "next_followup_date": today(),
                "last_sync": now_datetime(),
            })

            summary["created"] += 1

            summary["details"].append({
                "action": "CREATE",
                "customer": row.customer_name,
                "balance": outstanding,
                "priority": values["priority"],
            })

            if not dry_run:
                frappe.get_doc(values).insert(
                    ignore_permissions=True
                )

    for customer, current in existing_map.items():

        if customer not in seen:

            summary["review_required"] += 1

            summary["details"].append({
                "action": "REVIEW",
                "customer": customer,
                "reason": (
                    "Existing recovery account has no "
                    "matching Payment Ledger rows."
                ),
            })

    summary["eligible_balance"] = flt(
        summary["eligible_balance"], 2
    )

    if not dry_run:
        if settings.doctype == "Payment Recovery Settings":
            frappe.db.set_single_value(settings.doctype, "last_sync", now_datetime())
        else:
            # Internal sync metadata only; never stamp another company's Single.
            frappe.db.set_value(settings.doctype, settings.name, "last_sync", now_datetime())

    return summary
