<!-- UI_UX_CONSOLIDATION_2026_12_04 -->
# Unified UI/UX Guide

## Purpose

Provide consistent daily customer management without unnecessary
page switching or duplicate frontend implementations.

## Navigation

- Overview: Home and Command Center.
- Customers: Unified Customer Workspace.
- Recovery: advanced recovery, accounts and commitments.
- Credit: credit monitoring and request registers.
- Reports & History: follow-ups, allocations and assignment log.
- Administration: assignments and settings.

## Customer selection

Search by customer name or identifier, or eligible contact fields.
Use the autocomplete dropdown to select a customer. The profile
opens automatically. Clear selection to switch customers.

Search requests are debounced and obsolete responses are ignored.
Additional results can be loaded through the dropdown.

## Workspace

Use Overview, Accounts, Recovery, Credit, Risk and History.
Available actions depend on permissions and feature configuration.

Standalone pages remain available for cross-customer management.

## Frontend conventions

Reuse customer_selector.js, workspace_panels.js and
recovery_design.css. Keep custom styles application-scoped.
Preserve keyboard access, compact controls, loading feedback,
empty states and theme-aware colors.

Do not duplicate financial business rules in frontend components.
Never rely on frontend filtering for authorization.

## Deployment and troubleshooting

See INSTALLATION.md and TROUBLESHOOTING.md for asset deployment,
search compatibility, checkbox styling and sidebar customization
conflicts.

## Verification

Operator-reported browser checks passed on 2026-12-04.
See TESTING.md and LIMITATIONS.md for the exact verification
scope and remaining requirements.
