from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

import frappe

from payment_recovery.commitments.service import (
    money,
    text as validate_text,
)


def validate_amount(value):
    return money(value, positive=True)


FREQUENCIES = (
    "Daily",
    "Weekly",
    "Monthly",
)

AGREEMENT_MODELS = (
    "Fixed Outstanding",
    "Running Business",
)

WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

MAX_DURATION_DAYS = 730

MAX_INSTALLMENTS = 731

MAX_INTERVAL = 365

MAX_HOLIDAYS = 731

MAX_TOTAL = Decimal("100000000000")

CENT = Decimal("0.01")


def validate_date(value, label):

    if type(value) is date:

        return value

    if not isinstance(value, str):

        frappe.throw(
            label + " must use YYYY-MM-DD."
        )

    try:

        result = date.fromisoformat(value)

        if result.isoformat() != value:

            raise ValueError

        return result

    except (ValueError, TypeError):

        frappe.throw(
            "Invalid " + label + "."
        )


def validate_interval(value):

    if type(value) is int:

        interval = value

    elif (
        isinstance(value, str)
        and value.isascii()
        and value.isdigit()
        and len(value) <= 3
    ):

        interval = int(value)

    else:

        frappe.throw(
            "Interval must be a positive integer."
        )

    if not 1 <= interval <= MAX_INTERVAL:

        frappe.throw(
            "Interval is outside supported limits."
        )

    return interval


def validate_weekdays(values=None):

    if values is None:

        return tuple(range(7))

    if not isinstance(values, (list, tuple)):

        frappe.throw(
            "Invalid working days."
        )

    if not values or len(values) > 7:

        frappe.throw(
            "Select valid working days."
        )

    normalized = []

    for value in values:

        if (
            not isinstance(value, str)
            or value not in WEEKDAYS
        ):

            frappe.throw(
                "Invalid working day."
            )

        index = WEEKDAYS.index(value)

        if index in normalized:

            frappe.throw(
                "Duplicate working day."
            )

        normalized.append(index)

    return tuple(sorted(normalized))


def validate_holidays(values=None):

    if values is None:

        return set()

    if not isinstance(values, (list, tuple)):

        frappe.throw(
            "Invalid holiday exclusions."
        )

    if len(values) > MAX_HOLIDAYS:

        frappe.throw(
            "Too many holiday exclusions."
        )

    normalized = set()

    for value in values:

        holiday = validate_date(
            value,
            "holiday date",
        )

        if holiday in normalized:

            frappe.throw(
                "Duplicate holiday date."
            )

        normalized.add(holiday)

    return normalized


def validate_period(start_date, end_date):

    start = validate_date(
        start_date,
        "start date",
    )

    end = validate_date(
        end_date,
        "end date",
    )

    if end < start:

        frappe.throw(
            "Agreement end date precedes start date."
        )

    if (end - start).days > MAX_DURATION_DAYS:

        frappe.throw(
            "Agreement duration exceeds "
            "supported limits."
        )

    return start, end


def monthly_date(start, offset):

    month_index = (
        start.year * 12
        + start.month - 1
        + offset
    )

    year, month = divmod(
        month_index,
        12,
    )

    month += 1

    if year > 9999:

        return None

    day = min(
        start.day,
        monthrange(year, month)[1],
    )

    return date(year, month, day)


def generate_dates(
    start_date,
    end_date,
    frequency,
    interval=1,
    working_days=None,
    holidays=None,
):

    start, end = validate_period(
        start_date,
        end_date,
    )

    if frequency not in FREQUENCIES:

        frappe.throw(
            "Invalid payment frequency."
        )

    interval = validate_interval(
        interval
    )

    weekdays = validate_weekdays(
        working_days
    )

    excluded = validate_holidays(
        holidays
    )

    scheduled = []

    skipped = []

    span = (end - start).days

    candidates = []

    if frequency == "Daily":

        for offset in range(
            0,
            span + 1,
            interval,
        ):

            candidates.append(
                start + timedelta(days=offset)
            )

    elif frequency == "Weekly":

        # Weekly cycles are anchored to
        # the start date's weekday.

        for offset in range(
            0,
            span + 1,
            interval * 7,
        ):

            candidates.append(
                start + timedelta(days=offset)
            )

    else:

        offset = 0

        while True:

            candidate = monthly_date(
                start,
                offset,
            )

            if (
                candidate is None
                or candidate > end
            ):

                break

            candidates.append(candidate)

            offset += interval

    for candidate in candidates:

        if candidate.weekday() not in weekdays:

            skipped.append({
                "date": candidate.isoformat(),
                "reason": "Non-working day",
            })

            continue

        if candidate in excluded:

            skipped.append({
                "date": candidate.isoformat(),
                "reason": "Holiday",
            })

            continue

        scheduled.append(candidate)

    if not scheduled:

        frappe.throw(
            "Agreement has no eligible payment dates."
        )

    if len(scheduled) > MAX_INSTALLMENTS:

        frappe.throw(
            "Installment count exceeds supported limits."
        )

    return {

        "dates": scheduled,

        "skipped_dates": skipped,

        "frequency": frequency,

        "interval": interval,

        "start_date": start.isoformat(),

        "end_date": end.isoformat(),

    }


def build_schedule(
    agreement_model,
    installment_amount,
    start_date,
    end_date,
    frequency,
    interval=1,
    working_days=None,
    holidays=None,
    agreement_amount=None,
):

    if agreement_model not in AGREEMENT_MODELS:

        frappe.throw(
            "Invalid agreement model."
        )

    installment = validate_amount(
        installment_amount
    )

    target = None

    if agreement_model == "Fixed Outstanding":

        target = validate_amount(
            agreement_amount
        )

    elif agreement_amount not in (None, ""):

        frappe.throw(
            "Running Business agreements do not "
            "accept a fixed agreement amount."
        )

    dates = generate_dates(

        start_date,

        end_date,

        frequency,

        interval=interval,

        working_days=working_days,

        holidays=holidays,

    )

    rows = []

    total = Decimal("0.00")

    remaining = target

    for due in dates["dates"]:

        amount = installment

        if remaining is not None:

            if remaining <= 0:

                break

            amount = min(
                installment,
                remaining,
            )

        total += amount

        if total > MAX_TOTAL:

            frappe.throw(
                "Agreement schedule amount exceeds "
                "supported limits."
            )

        rows.append({

            "installment_number":
                len(rows) + 1,

            "due_date":
                due.isoformat(),

            "expected_amount":
                float(amount),

            "is_adjusted_installment":
                amount != installment,

        })

        if remaining is not None:

            remaining -= amount

    if remaining is not None and remaining > 0:

        frappe.throw(
            "Agreement period is too short to "
            "cover the fixed agreement amount."
        )

    return {

        "agreement_model":
            agreement_model,

        "frequency":
            frequency,

        "interval":
            dates["interval"],

        "start_date":
            dates["start_date"],

        "end_date":
            dates["end_date"],

        "installment_amount":
            float(installment),

        "agreement_amount": (
            float(target)
            if target is not None
            else None
        ),

        "installment_count":
            len(rows),

        "expected_total":
            float(total),

        "first_payment_date":
            rows[0]["due_date"],

        "last_payment_date":
            rows[-1]["due_date"],

        "skipped_dates":
            dates["skipped_dates"],

        "installments":
            rows,

    }


def validate_agreement_title(value):

    return validate_text(
        value,
        "Agreement title",
        maximum=140,
    )
