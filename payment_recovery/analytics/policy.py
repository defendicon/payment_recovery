"""Site-free reporting contracts; database adapters must enforce native scope.

Current portfolio membership and management lifecycle states are not historical
snapshots. Date boundaries constrain financial postings or the declared event
window; they never invent past assignments or reconstruct unrecorded states.
"""
from dataclasses import dataclass
from datetime import date,datetime,timedelta

DATASETS = frozenset({'portfolio','collections','commitments','agreements','allocations',
    'advances','credit_risk','forecast_accuracy','communications','escalations',
    'financial_reviews','targets','credit_holds','temporary_credit','credit_approvals','credit_positions'})
STATUSES = {
    'credit_positions': {'Excluded','Disabled','On Hold','Not Configured','Over Limit','Limit Reached','Near Limit','Within Limit'},
    'portfolio': {'Active','On Hold','Settled','Excluded'},
    'collections': {'Submitted'},
    'commitments': {'Upcoming','Due Today','Partially Paid','Completed','Broken Promise',
                    'Partially Paid - Overdue','Cancelled','Superseded'},
    'agreements': {'Pending Approval','Approved','Rejected','Active','Suspended','Completed','Cancelled','Expired'},
    'allocations': {'Active','Reversed'}, 'advances': {'Active','Revoked'},
    'credit_risk': {'Open','Resolved'},'forecast_accuracy': {'Completed','Incomplete'},
    'communications': {'Draft','Initiated','Queued','Sending','Unknown','Failed','Sent',
                       'Delivered','Acknowledged','Cancelled','Suppressed'},
    'escalations': {'Open','Acknowledged','Resolved'},'financial_reviews': {'Open','Acknowledged'},
    'targets': {'Active','Inactive'},
    'credit_holds': {'Pending','Approved','Rejected'},
    'temporary_credit': {'Pending','Approved','Rejected'},
    'credit_approvals': {'Pending','Approved','Rejected'},
}
PURPOSES = frozenset({'GENERAL_RECOVERY','SPECIFIC_INVOICE','OPENING_BALANCE','SPECIAL_SETTLEMENT','OTHER'})
GROUPS = {
    'credit_positions': {'customer','officer','status'},
    'portfolio': {'customer','officer','priority','status'},
    'collections': {'customer','officer','day','purpose','payment_mode'},
    'commitments': {'customer','officer','status','purpose','day'},
    'agreements': {'customer','officer','status','purpose'},
    'allocations': {'customer','officer','status','purpose','day'},
    'advances': {'customer','officer','status','purpose'},
    'credit_risk': {'customer','officer','status','severity'},
    'forecast_accuracy': {'snapshot','horizon'},
    'communications': {'customer','officer','status','channel','event'},
    'escalations': {'customer','officer','status','event'},
    'financial_reviews': {'customer','officer','status'},
    'targets': {'customer','officer','scope'},
    'credit_holds': {'customer','officer','status'},
    'temporary_credit': {'customer','officer','status'},
    'credit_approvals': {'customer','officer','status'},
}
TIME_BASIS = {
    'credit_positions':'Current credit exposure and effective policy at execution (today only); date window does not reconstruct historical policy. Limits are per customer and are not pooled facilities.',
    'credit_holds':'Request creation window; decision history, not inferred currently effective hold.',
    'temporary_credit':'Request creation window; approval validity at as_of, not inferred currently effective limit.',
    'credit_approvals':'Request creation window; decision history, overlapping approvals are not additive limits.',
    'portfolio':'Current portfolio, follow-up schedule and promise balances; native ERPNext aging on the configured receivable account at as_of. From/to dates do not filter this current portfolio.',
    'collections':'Currently submitted qualifying receipt posting dates; historical officer evidence within current authorized customer scope.',
    'commitments':'Promise due-date window; current received/remaining balances and lifecycle state.',
    'agreements':'Agreement start-date window; current agreement and installment state.',
    'allocations':'Receipt posting-date window; current allocation/reversal state, not extra cash.',
    'advances':'Current confirmed instructions and their current unused capacity, not extra receipts.',
    'credit_risk':'Current risk/exposure state and explicitly reported assessment freshness.',
    'forecast_accuracy':'Snapshot generation-date window; each immutable forecast is a separate observation, not additive cash.',
    'communications':'Message creation-date window; current recorded delivery/acknowledgment state.',
    'escalations':'Escalation opening-date window; current lifecycle/SLA state.',
    'financial_reviews':'Review creation-date window; current discrepancy/review state.',
    'targets':'Target-period overlap; calendar proration and qualifying receipts; scopes are not additive cash.',
}
FIELDS = frozenset({'company','from_date','to_date','as_of','customer','officer','priority',
    'status','purpose_code','payment_mode','group_by','page','page_size'})


def day(value,label):
    if type(value) is date:return value
    if isinstance(value,datetime) or not isinstance(value,str) or len(value)!=10:
        raise ValueError(label+' must use YYYY-MM-DD.')
    try:parsed=date.fromisoformat(value)
    except ValueError:raise ValueError(label+' must use YYYY-MM-DD.') from None
    if parsed.isoformat()!=value:raise ValueError(label+' must use YYYY-MM-DD.')
    return parsed


def name(value,label):
    if value is None or value=='':return None
    if (not isinstance(value,str) or len(value)>140 or not value.strip()
            or any(ord(char)<32 or ord(char)==127 for char in value)):
        raise ValueError('Invalid '+label+'.')
    return value.strip()


def integer(value,label,low,high):
    if isinstance(value,str) and value.isascii() and value.isdigit() and len(value)<=6:
        value=int(value)
    if type(value) is not int or not low<=value<=high:
        raise ValueError('Invalid '+label+'.')
    return value


@dataclass(frozen=True)
class Filters:
    dataset: str
    as_of: date
    from_date: date
    to_date: date
    company: str|None=None
    customer: str|None=None
    officer: str|None=None
    priority: str|None=None
    status: str|None=None
    purpose_code: str|None=None
    payment_mode: str|None=None
    group_by: str|None=None
    page: int=1
    page_size: int=50

    @property
    def offset(self):return (self.page-1)*self.page_size

    @property
    def time_basis(self):return TIME_BASIS[self.dataset]


def parse_filters(dataset,values,*,today):
    if not isinstance(dataset,str) or dataset not in DATASETS:raise ValueError('Unsupported recovery report.')
    if not isinstance(values,dict) or set(values)-FIELDS:
        raise ValueError('Unsupported recovery report filters.')
    current=day(today,'Today')
    as_of=day(values.get('as_of') or current,'As of')
    end=day(values.get('to_date') or as_of,'To date')
    start=day(values.get('from_date') or end-timedelta(days=29),'From date')
    future_schedule = dataset in ('commitments', 'agreements', 'targets')
    latest = as_of + timedelta(days=365) if future_schedule else as_of
    if as_of>current or end>latest or start>end or (end-start).days>365:
        raise ValueError('Use an inclusive period of at most 366 days. Only promise, agreement and target schedules may extend up to 365 days beyond as_of.')
    optional={field:name(values.get(field),field.replace('_',' ')) for field in (
        'company','customer','officer','priority','status','purpose_code','payment_mode','group_by')}
    if optional['priority'] not in (None,'Normal','High','Critical'):
        raise ValueError('Invalid recovery priority.')
    if optional['status'] is not None and optional['status'] not in STATUSES[dataset]:
        raise ValueError('Invalid report status.')
    if optional['group_by'] is not None and optional['group_by'] not in GROUPS[dataset]:
        raise ValueError('Unsupported grouping for this report.')
    if optional['purpose_code'] and (dataset not in ('collections','commitments','agreements','allocations','advances')
                                    or optional['purpose_code'] not in PURPOSES):
        raise ValueError('Unsupported purpose filter.')
    if optional['payment_mode'] and dataset!='collections':
        raise ValueError('Payment mode applies only to qualifying receipt reports.')
    page=integer(values.get('page',1),'page',1,500)
    size=integer(values.get('page_size',50),'page size',1,200)
    if (page-1)*size>10000:raise ValueError('Refine filters before requesting a deeper page.')
    return Filters(dataset=dataset,as_of=as_of,from_date=start,to_date=end,**optional,page=page,page_size=size)
