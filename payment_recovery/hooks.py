app_name = "payment_recovery"
app_title = "Payment Recovery"
app_publisher = "Farooq Chemical Works"
app_description = "Customer Payment Recovery Management for ERPNext"
app_email = "robin001100110@gmail.com"
app_license = "mit"


scheduler_events = {"cron": {"*/15 * * * *": [
    "payment_recovery.configuration.jobs.scheduled_recovery_cycle"
]}}
add_to_apps_screen = []
add_to_apps_screen.append({
    "name": "payment_recovery",
    "logo": "/assets/payment_recovery/images/payment_recovery.svg",
    "title": "Payment Recovery",
    "route": "/desk/payment-recovery/payment-recovery-center",
    "has_permission": "payment_recovery.launcher.has_app_permission",
})


# Enterprise Recovery Role Fixtures

fixtures = globals().get("fixtures", [])

fixtures.append({
    "dt": "Role",
    "filters": [
        ["name", "in", [
            "Payment Recovery User",
            "Payment Recovery Officer",
            "Payment Recovery Supervisor",
            "Payment Recovery Manager",
            "Payment Recovery Auditor",
            "Payment Recovery Administrator",
        ]]
    ],
})


# Enterprise Document Security

permission_query_conditions = globals().get(
    "permission_query_conditions", {}
)

permission_query_conditions.update({
    "Customer Recovery Account":
        "payment_recovery.security.document_access.account_query",
    "Payment Recovery Follow-up":
        "payment_recovery.security.document_access.followup_query",
    "Customer Payment Commitment":
        "payment_recovery.security.document_access.commitment_query",
    "Recovery Payment Allocation":
        "payment_recovery.security.document_access.allocation_query",
})

has_permission = globals().get(
    "has_permission", {}
)

for recovery_doctype in (
    "Customer Recovery Account",
    "Payment Recovery Follow-up",
    "Customer Payment Commitment",
    "Recovery Payment Allocation",
):
    has_permission[recovery_doctype] = (
        "payment_recovery.security.document_access.document_permission"
    )

has_permission["Payment Recovery Settings"] = (
    "payment_recovery.security.document_access.settings_permission"
)


# Enterprise Application Branding

app_logo_url = (
    "/assets/payment_recovery/images/"
    "payment_recovery.svg"
)


# Enterprise Assignment Security

permission_query_conditions.update({
    "Recovery Assignment Log":
        "payment_recovery.security.document_access.assignment_log_query",
})

has_permission["Recovery Assignment Log"] = (
    "payment_recovery.security.document_access.document_permission"
)


# PHASE 4G MASTER DATA SECURITY

permission_query_conditions.update({
    "Company":
        "payment_recovery.security.master_access.company_query",
    "Customer":
        "payment_recovery.security.master_access.customer_query",
})

has_permission.update({
    "Company":
        "payment_recovery.security.master_access.document_permission",
    "Customer":
        "payment_recovery.security.master_access.document_permission",
})

after_install = [
    "payment_recovery.security.setup.ensure_master_permissions",
]

after_migrate = [
    "payment_recovery.security.setup.ensure_master_permissions",
]

# Abort unsafe upgrades before metadata/DDL; preserve all legacy account keys.
before_migrate = ["payment_recovery.account_identity.preflight", "payment_recovery.upgrade.preflight"]
for _pr_identity_hooks in (after_install, after_migrate):
    _pr_identity_hooks.append("payment_recovery.account_identity.ensure_constraint")


# PHASE 4G DOCUMENT SHARING POLICY

doc_events = globals().get("doc_events", {})

doc_events.setdefault(
    "DocShare", {}
).setdefault(
    "validate", []
).append(
    "payment_recovery.security.sharing.validate_share"
)

doc_events.setdefault(
    "User", {}
).setdefault(
    "validate", []
).append(
    "payment_recovery.security.sharing.validate_reader_assignment"
)



permission_query_conditions["Contact"] = "payment_recovery.security.master_access.contact_query"
has_permission["Contact"] = "payment_recovery.security.master_access.contact_permission"
permission_query_conditions["Recovery Company Settings"] = "payment_recovery.configuration.access.query"
has_permission["Recovery Company Settings"] = "payment_recovery.configuration.access.permission"

from hashlib import sha256 as _sha256
from pathlib import Path as _Path


def _asset(path):
    digest = _sha256((_Path(__file__).parent / "public" / path).read_bytes()).hexdigest()[:12]
    return f"/assets/payment_recovery/{path}?v={digest}"


app_include_js = [_asset("js/" + script + ".js") for script in
                  ("customer_selector", "simple_recovery", "workspace_panels", "receivable_defaults")]
app_include_css = [_asset("css/recovery_design.css")]
