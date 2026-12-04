"""Exact financial summaries over already-authorized, bounded source facts.

These functions perform no reads/writes and confer no access. Adapters must prove
company/customer/native permissions, normalize source identities and supply the
company currency. Raw ledger rows are not netted voucher positions. Promise
applications, purpose confirmations and snapshot observations are not extra cash.
"""
from collections import defaultdict
from decimal import Decimal,InvalidOperation,ROUND_HALF_UP,localcontext
from payment_recovery.analytics.policy import day,PURPOSES

ZERO=Decimal('0.00')
CENT=Decimal('0.01')
UNKNOWN_OFFICER='Unknown Historical Assignment'
UNCONFIRMED_PURPOSE='Unconfirmed Purpose'


def money(value):
    if value is None:return ZERO
    if isinstance(value,bool) or len(str(value))>128:raise ValueError('Invalid reporting amount.')
    try:
        number=Decimal(str(value))
        if not number.is_finite() or number.copy_abs()>Decimal('1e18'):raise ValueError('Invalid reporting amount.')
        return number.quantize(CENT,rounding=ROUND_HALF_UP)
    except (InvalidOperation,TypeError):raise ValueError('Invalid reporting amount.') from None


def positive(value,*,zero=True):
    number=money(value)
    if number<0 or (not zero and number==0):raise ValueError('Expected a nonnegative reporting amount.')
    return number


def percent(numerator,denominator):
    numerator=positive(numerator);denominator=positive(denominator)
    if not denominator:return None
    with localcontext() as context:
        context.prec=50
        return (numerator/denominator*100).quantize(CENT,rounding=ROUND_HALF_UP)


def unique(rows,key='reference'):
    seen=set()
    for row in rows:
        if not isinstance(row,dict):raise ValueError('Invalid report source fact.')
        identity=row.get(key)
        if not isinstance(identity,str) or not identity.strip() or len(identity)>1000 or identity in seen:
            raise ValueError('Missing or duplicate source identity.')
        seen.add(identity)
        yield row


def currency(row,expected):
    if not isinstance(expected,str) or not expected or row.get('currency')!=expected:
        raise ValueError('Unlike or unknown currencies cannot be added.')


def aging_bucket(due_date,as_of):
    if due_date is None or due_date=='':return 'Unknown Due Date'
    days=(day(as_of,'As of')-day(due_date,'Due date')).days
    if days<0:return 'Not Due'
    for upper,label in ((30,'0-30'),(60,'31-60'),(90,'61-90'),(120,'91-120')):
        if days<=upper:return label
    return '121+'


def position_totals(positions,*,company_currency):
    """Input is one net outstanding position per normalized voucher/term identity."""
    debit=credit=ZERO;count=0
    for row in unique(positions,'position_key'):
        currency(row,company_currency);value=money(row.get('outstanding'))
        debit+=max(ZERO,value);credit+=max(ZERO,-value);count+=1
    return dict(gross_receivable=debit,unallocated_credit=credit,net_outstanding=debit-credit,
                position_count=count,currency=company_currency)


def eligible_receipts(rows,*,company_currency):
    result=[]
    for row in unique(rows):
        if type(row.get('docstatus')) is not int or row['docstatus'] not in (0,1,2):
            raise ValueError('Unknown receipt submission state.')
        if row.get('is_opening') not in ('Yes','No'):raise ValueError('Unknown opening receipt state.')
        if (row['docstatus']!=1 or row.get('payment_type')!='Receive'
                or row.get('party_type')!='Customer' or row['is_opening']!='No'):
            continue
        if any(not isinstance(row.get(field),str) or not row[field] for field in ('company','customer')):
            raise ValueError('Missing receipt company/customer scope.')
        for field in ('historical_officer','payment_mode'):
            if row.get(field) is not None and not isinstance(row[field],str):
                raise ValueError('Invalid receipt grouping dimension.')
        currency(row,company_currency);amount=money(row.get('amount'))
        if amount>0:result.append({**row,'amount':amount})
    return result


def receipt_totals(rows,*,company_currency):
    receipts=eligible_receipts(rows,company_currency=company_currency)
    customer=defaultdict(lambda:ZERO);officer=defaultdict(lambda:ZERO);mode=defaultdict(lambda:ZERO)
    for row in receipts:
        if not row.get('customer'):raise ValueError('Missing receipt customer.')
        customer[row['customer']]+=row['amount']
        officer[row.get('historical_officer') or UNKNOWN_OFFICER]+=row['amount']
        mode[row.get('payment_mode') or 'Unspecified']+=row['amount']
    return dict(actual_receipts=sum((row['amount'] for row in receipts),ZERO),receipt_count=len(receipts),
                by_customer=dict(customer),by_historical_officer=dict(officer),by_payment_mode=dict(mode),
                currency=company_currency)


def receipt_purposes(rows,instructions,*,company_currency):
    receipts={row['reference']:row for row in eligible_receipts(rows,company_currency=company_currency)}
    confirmed={}
    for instruction in unique(instructions,'payment_entry'):
        reference=instruction['payment_entry']
        if reference not in receipts:raise ValueError('Purpose instruction outside the receipt set.')
        receipt=receipts[reference]
        currency(instruction,company_currency)
        if (instruction.get('customer')!=receipt.get('customer')
                or instruction.get('company')!=receipt.get('company')):
            raise ValueError('Purpose instruction scope mismatch.')
        if instruction.get('status') not in ('Active','Revoked'):raise ValueError('Invalid purpose instruction state.')
        if instruction['status']=='Revoked':continue
        if instruction.get('purpose_code') not in PURPOSES:raise ValueError('Unsupported confirmed payment purpose.')
        amount=positive(instruction.get('confirmed_amount'),zero=False)
        if amount>receipt['amount']:raise ValueError('Confirmed purpose exceeds qualifying receipt.')
        confirmed[reference]=(instruction['purpose_code'],amount)
    totals=defaultdict(lambda:ZERO)
    for reference,receipt in receipts.items():
        purpose,amount=confirmed.get(reference,(UNCONFIRMED_PURPOSE,ZERO))
        if amount:totals[purpose]+=amount
        remaining=receipt['amount']-amount
        if remaining:totals[UNCONFIRMED_PURPOSE]+=remaining
    return dict(totals)


def target_progress(amount,start,end,as_of,actual):
    start=day(start,'Target start');end=day(end,'Target end');current=day(as_of,'As of')
    if end<start:raise ValueError('Invalid target period.')
    target=positive(amount,zero=False);actual=positive(actual)
    days=(end-start).days+1;elapsed=max(0,(min(current,end)-start).days+1)
    if elapsed==0 and actual:raise ValueError('Actual receipts supplied before target starts.')
    to_date=money(target*elapsed/days)
    return dict(target_amount=target,target_to_date=to_date,actual_receipts=actual,
        target_remaining=max(ZERO,target-actual),shortfall_to_date=max(ZERO,to_date-actual),
        achievement_percent=percent(actual,target),period_days=days,elapsed_days=elapsed,
        period_completed=current>end)


def forecast_accuracy(projected,capped,actual,period_end,as_of):
    gross=positive(projected);actual=positive(actual);cap=positive(capped) if capped is not None else None
    if cap is not None and cap>gross:raise ValueError('Capped projection exceeds gross projection.')
    completed=day(as_of,'As of')>day(period_end,'Forecast period end')
    return dict(projected=gross,balance_capped_projection=cap,actual=actual,period_completed=completed,
        forecast_error=actual-gross if completed else None,
        absolute_error=abs(actual-gross) if completed else None,
        capped_forecast_error=actual-cap if completed and cap is not None else None,
        realization_percent=percent(actual,gross),
        final_realization_percent=percent(actual,gross) if completed else None)
