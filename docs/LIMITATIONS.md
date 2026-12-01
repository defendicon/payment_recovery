# Current limitations and validation gaps

- One configured company/receivable account for recovery; multi-company and fresh-install/upgrade regression incomplete. Ledger covers leaf receivable accounts in that company under its own stated scope.
- One active commitment per recovery account. Multiple, recurring and purpose-based commitments are deferred. Legacy matching is implemented but disabled in the validated deployment; same-day and currency ambiguity, split allocations and purpose verification are unresolved. Commitment status may be stale while matching is off.
- Credit policies and holds are monitoring only; no automatic ERPNext sales blocking or native limit update.
- Aging independent coverage supports verified company-currency invoice/payment cases, not all journal/FX/complex cases. Persistent mismatch reporting is limited by guarded eligibility. Immediate failed-assessment health and alert aggregate freshness need hardening; stale dashboard amounts remain visible. Do not use the weaker legacy aging APPLY path.
- Historical reports reflect current accounting records, not immutable past snapshots. Native payment schedule details may change. Statement fingerprints are request-time checks, not snapshots.
- Ledger supports selected voucher types; complex Journal Entry scenarios and foreign-currency handling remain limited. Row limits: 20,000 ledger / 10,000 export. Large-data performance unverified.
- Actual restricted-user HTTP coverage, full export regression output, cross-company tests and real payment/cancellation-to-risk lifecycle tests are incomplete. Browser print and filter interactions are not all independently confirmed.
- PDF uses a generic company header; letterhead, consolidated customer statements and repeated customer metadata on every page are optional future enhancements.
- Public release pattern scan is not a full security audit. Review repository history and metadata, HTTPS and cache/privacy configuration before broader rollout.
