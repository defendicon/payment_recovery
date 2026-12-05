"""Company rows only; native total rows must never sum mixed currencies."""
from frappe import _
from payment_recovery.analytics.consolidated import DATASETS, run


def execute(filters=None):
    result = run(dict(filters or {}))
    money, counts = DATASETS[result['dataset']]
    columns = [dict(fieldname='company', label=_('Company'), fieldtype='Link', options='Company', width=240),
               dict(fieldname='currency', label=_('Currency'), fieldtype='Link', options='Currency', width=90),
               dict(fieldname='status', label=_('Availability'), fieldtype='Data', width=100)]
    columns += [dict(fieldname=field, label=_(field.replace('_', ' ').title()),
                     fieldtype='Currency', options='currency', width=160) for field in money]
    columns += [dict(fieldname=field, label=_(field.replace('_', ' ').title()),
                     fieldtype='Int', width=130) for field in counts]
    # Separate labeled currency summary cards; there is no grand total row.
    summary = [dict(label=_(field.replace('_', ' ').title()) + ' (' + row['currency'] + ')',
                    value=row[field], datatype='Currency', currency=row['currency'])
               for row in result['currency_totals'] for field in money]
    return columns, result['records'], _(result['definition']), None, summary, 1
