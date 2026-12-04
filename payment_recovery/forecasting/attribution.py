"""Historical receipt attribution using recovery assignment logs."""

from collections import defaultdict

import frappe
from frappe.utils import getdate

UNKNOWN = "Unknown Historical Assignment"
AMBIGUOUS = "Ambiguous Assignment"
UNASSIGNED = "Unassigned"


def load_history(settings, accounts):

    names = sorted({row.name for row in accounts})

    if not names:
        return {}

    rows = frappe.get_all(
        "Recovery Assignment Log",
        filters={
            "company": settings.company,
            "recovery_account": ["in", names],
        },
        fields=[
            "name",
            "recovery_account",
            "customer",
            "previous_officer",
            "new_officer",
            "assigned_on",
        ],
        order_by="assigned_on asc, name asc",
        limit_page_length=0,
    )

    result = defaultdict(list)

    account_map = {
        row.name: row for row in accounts
    }

    for row in rows:

        account = account_map.get(row.recovery_account)

        if not account:
            continue

        if row.customer != account.customer:
            frappe.throw(
                "Assignment history customer mismatch."
            )

        result[row.recovery_account].append(row)

    return dict(result)


def resolve_officer(account, posting_date, history):

    payment_date = getdate(posting_date)

    logs = history.get(account.name, [])

    if not logs:
        return UNKNOWN

    # Verify continuity of recorded assignment changes.

    previous = None

    for index, row in enumerate(logs):

        if not row.assigned_on:
            return UNKNOWN

        if index and (
            (row.previous_officer or "")
            != (previous or "")
        ):
            return UNKNOWN

        previous = row.new_officer

    if (
        (logs[-1].new_officer or "")
        != (account.assigned_user or "")
    ):
        return UNKNOWN

    # Phase 5 verified history boundary
    # Never assume the first recorded assignment existed
    # before its effective date.

    first_date = getdate(logs[0].assigned_on)

    if payment_date < first_date:
        return UNKNOWN

    officer = logs[0].previous_officer

    for row in logs:

        effective_date = getdate(row.assigned_on)

        if effective_date == payment_date:
            return AMBIGUOUS

        if effective_date > payment_date:
            break

        officer = row.new_officer

    return officer or UNASSIGNED


def build_attribution(settings, accounts, receipts):

    history = load_history(settings, accounts)

    account_map = {
        row.customer: row for row in accounts
    }

    result = []

    for receipt in receipts:

        account = account_map.get(receipt["customer"])

        if not account:
            frappe.throw(
                "Receipt outside permitted recovery scope."
            )

        officer = resolve_officer(
            account,
            receipt["date"],
            history,
        )

        result.append({
            **receipt,
            "historical_officer": officer,
        })

    return result
