"""Pure sales-decision and current ERPNext exposure arithmetic.

All inputs are company-currency values. Readers must supply complete current
sources and enforce their scope; this module does not authorize any operation.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

ZERO = Decimal('0.00')
DOCUMENTS = ('Sales Order', 'Delivery Note', 'Sales Invoice')
MODES = ('OFF', 'Warning', 'Block')
CONDITIONS = ('CREDIT_HOLD', 'NO_APPROVED_LIMIT', 'APPROVED_LIMIT_EXCEEDED',
              'OVERDUE_RECEIVABLE', 'BROKEN_PROMISE', 'RISK_THRESHOLD')


def number(value):
    try:
        result = Decimal(str(value if value is not None else 0))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError('Invalid enforcement amount.') from None
    if not result.is_finite() or abs(result) > Decimal('1000000000000000'):
        raise ValueError('Invalid enforcement amount.')
    return result


def money(value):
    return number(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def exposure(ledger, orders, delivery_items, billed_items):
    """Mirror installed native GL + open SO + standalone unbilled DN basis.

    Rows use base/company amounts except DN item and billed item amounts, which
    share the native delivery currency. The ratio translates them to company
    currency. Do not sum item company amounts into document grand totals.
    """
    financial = sum((number(r['debit']) - number(r['credit']) for r in ledger), ZERO)
    sales = ZERO
    for row in orders:
        billed = number(row['per_billed'])
        if billed < 0 or billed > 100:
            raise ValueError('Invalid order billing percentage requires review.')
        sales += number(row['base_grand_total']) * (100 - billed) / 100
    billed = {}
    for row in billed_items:
        key = row['dn_detail']
        billed[key] = billed.get(key, ZERO) + number(row['amount'])
    delivery = ZERO
    for row in delivery_items:
        amount = number(row['amount'])
        used = billed.get(row['name'], ZERO)
        net = number(row['base_net_total'])
        if amount > used and net:
            delivery += (amount - used) / net * number(row['base_grand_total'])
    return dict(financial_outstanding=money(financial), sales_order_exposure=money(sales),
                delivery_exposure=money(delivery), total_credit_exposure=money(financial + sales + delivery))


def decide(mode, facts, *, check_limit=False, require_limit=False, check_hold=False,
           overdue_threshold=None, broken_threshold=None, risk_threshold=None):
    if mode not in MODES:
        raise ValueError('Invalid enforcement mode.')
    reasons = []
    if mode != 'OFF':
        if check_hold and facts.get('credit_hold'):
            reasons.append('CREDIT_HOLD')
        limit = facts.get('effective_approved_limit')
        if (check_limit or require_limit) and limit is None:
            if require_limit:
                reasons.append('NO_APPROVED_LIMIT')
        elif check_limit and number(facts['total_credit_exposure']) > number(limit):
            reasons.append('APPROVED_LIMIT_EXCEEDED')
        for threshold, field, code in (
            (overdue_threshold, 'overdue_receivable', 'OVERDUE_RECEIVABLE'),
            (broken_threshold, 'broken_promise_amount', 'BROKEN_PROMISE'),
            (risk_threshold, 'risk_score', 'RISK_THRESHOLD'),
        ):
            if threshold is not None and number(facts.get(field)) > number(threshold):
                reasons.append(code)
    return dict(mode=mode, outcome=('BLOCK' if mode == 'Block' else 'WARN') if reasons else 'ALLOW',
                reasons=reasons)
