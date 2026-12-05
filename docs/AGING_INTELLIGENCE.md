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

Aging synchronization creates/updates/reopens verified risks, and resolves absent risks only with verified observation and applicable detector enabled. Historical risk records are retained. A 45-minute freshness window marks old conditions stale and excludes stale conditions from merged alert customer risks. Phase10 current KPI amounts/counts exclude stale observations; stored_open_conditions and stale counts retain historical visibility. Durable assessment health now independently gates current KPI/alert amounts; final release checks remain in progress. Timestamp freshness does not prove the latest company-wide assessment succeeded.

Phase10 legacy APPLY delegates to the scheduled guarded assessment path and requires its designated named actor and feature gates. Legacy preview remains available. Neither path bypasses independent source coverage. See [limitations](LIMITATIONS.md).

<!-- PHASE4_V2_DOCUMENTATION -->
## Commitment and agreement context

Receivable aging and recovery promises are distinct concepts.

A promised payment does not reduce invoice outstanding or change
accounting aging. Only native accounting transactions determine
receivable balances and their reconciliation.

Overdue commitments and broken promises provide additional recovery
signals without replacing aging risk calculation.

Forecasting is released as a distinct projection layer and does not change aging.

<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
## Workspace integration

Customer aging and risk information are available through the
grouped customer workspace.

Existing aging calculations, risk evaluation and freshness
requirements remain applicable.

## Durable assessment health (Phase10 unreleased)

Recovery Aging Health uses a structured company/customer pair hash and checks
stored ownership before accepting health. It stores only latest company/customer assessment scope, status,
actor/time and sanitized error type. It is operational state, distinct from the
retained risk register and immutable audit models. Verified customer health must
belong to the latest completed company run and be at least as recent as detection.
Missing, failed, review or superseded health suppresses current amounts and alerts;
the native register retains the open risk and its original last detection. A new
verified run restores eligibility. Forty-five-minute recency still applies.

Health/risk changes commit together. A failed whole stage rolls back first; the
transaction owner persists only sanitized company failure before alert calculation.
If that health write fails, the cycle fails instead of sending unverified alerts.
Per-customer failures remain review states; partial system failure is visible in
company-job results. Preview writes no health. Migration creates an empty health
table and activates nothing; old risks await the next normally enabled verified
assessment, rather than receiving invented successful health. Do not run an enabled
production test to populate it. Native health mutations/shares/import/export are
restricted; failed evidence is not a reason to alter accounting or detection times.


A held/unverified observation is not settlement. Management summary ToDos are not
closed solely because aging evidence became unavailable; the operation reports
ASSESSMENT REVIEW REQUIRED. Alert aggregates retain excluded-condition counts
without including their financial amounts. KPI sums describe the verified recent
subset, not a measured zero balance for an unverified customer.
