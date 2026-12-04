# Receivable aging intelligence

## Aging report
Uses native Accounts Receivable with company/customer scope, report date, Due Date or Posting Date basis, and optional payment-term breakdown. Buckets: future/not due, 0–30, 31–60, 61–90, 91–120 and 121+ days. Positive receivables, credits and net receivable are separate. Credits must not be presented as cash collection. Historical installment calculations may reflect current Payment Schedule data.

## Verification
Scheduled assessment uses current-date Due Date aging without payment-term splitting. It checks native net, GL and Payment Ledger totals, bucket consistency, source permissions and independent voucher coverage. Independent verification supports company-currency Sales Invoices and Payment Entries, including verified sales returns and target mapping. Unsupported or incomplete coverage blocks guarded writes/resolution. Journal and foreign-currency complexity require review.

## Risk codes
| Code | Meaning |
|---|---|
| OVERDUE_RECEIVABLES | Collectible overdue above configured threshold |
| AGING_30_PLUS | 30+ day risk tier |
| AGING_60_PLUS | 60+ day risk tier |
| AGING_90_PLUS | 90+ day risk tier |
| UNALLOCATED_CREDIT | Payment credits requiring review |
| ZERO_NET_OPEN_VOUCHERS | Positive and credit vouchers offset to zero net |
| AGING_RECONCILIATION_MISMATCH | Accounting consistency concern (persistence limited) |

Collectible overdue is a conservative estimate, bounded by positive overdue and net receivable after credits; it is not a promise or cash forecast. Only the highest applicable overdue tier is emitted. Separate accounting-review risks can coexist.

Aging synchronization creates/updates/reopens verified risks, and resolves absent risks only with verified observation and applicable detector enabled. Historical risk records are retained. A 45-minute freshness window marks old conditions stale and excludes stale conditions from merged alert customer risks. Stored dashboard summaries can still contain stale amounts; alert aggregate freshness and immediate failed-assessment suppression require further hardening. Timestamp freshness does not prove the latest company-wide assessment succeeded.

The legacy Administrator aging sync is not the scheduled guarded path; do not use it for production APPLY. See [limitations](LIMITATIONS.md).

<!-- PHASE4_V2_DOCUMENTATION -->
## Commitment and agreement context

Receivable aging and recovery promises are distinct concepts.

A promised payment does not reduce invoice outstanding or change
accounting aging. Only native accounting transactions determine
receivable balances and their reconciliation.

Overdue commitments and broken promises provide additional recovery
signals without replacing aging risk calculation.

Forecasting and further cross-module risk integration remain
future development stages.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Workspace integration

Customer aging and risk information are available through the
grouped customer workspace.

Existing aging calculations, risk evaluation and freshness
requirements remain applicable.
