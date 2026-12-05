"""Site-free company selection contract for the Phase 8 registry adapter.

Selection never authorizes a company. The database adapter must verify an enabled
user/capability, native Company scope, configured identity and receivable account.
An explicit denied/missing company must never fall back to another company's data.
"""


def company_name(value):
    if value is None or value == '':
        return None
    if (not isinstance(value, str) or len(value) > 140 or value != value.strip()
            or not value or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise ValueError('Invalid recovery company.')
    return value


def resolve_company(requested=None, *, context=None, default=None):
    requested = company_name(requested)
    context = company_name(context)
    default = company_name(default)
    if requested and context and requested != context:
        raise ValueError('Recovery company conflicts with the current execution scope.')
    selected = requested or context or default
    if not selected:
        raise ValueError('Configure a recovery company first.')
    return selected


def validate_account_binding(company, account):
    """Validate database metadata supplied by the future native registry adapter."""
    selected = company_name(company)
    if (not selected or not isinstance(account, dict) or account.get('company') != selected
            or account.get('account_type') != 'Receivable' or account.get('is_group') not in (0, False)):
        raise ValueError('Invalid recovery receivable account for company.')
