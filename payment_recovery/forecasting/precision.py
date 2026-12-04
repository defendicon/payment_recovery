from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import frappe

from payment_recovery.commitments.service import money, ZERO


def normalize_amount(value):

    try:
        amount = Decimal(str(value if value is not None else 0))

    except (InvalidOperation, ValueError, TypeError):

        frappe.throw("Invalid forecasting monetary value.")

    if not amount.is_finite():

        frappe.throw("Non-finite forecasting monetary value.")

    return amount.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def normalize_outstanding(value):

    amount = normalize_amount(value)

    return money(max(ZERO, amount))


def normalize_estimate(value):

    amount = normalize_amount(value)

    return money(max(ZERO, amount))
