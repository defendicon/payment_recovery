app_name = "payment_recovery"
app_title = "Payment Recovery"
app_publisher = "Farooq Chemical Works"
app_description = "Advanced Customer Payment Recovery Management for ERPNext"
app_email = "robin001100110@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "payment_recovery",
# 		"logo": "/assets/payment_recovery/logo.png",
# 		"title": "Payment Recovery",
# 		"route": "/payment_recovery",
# 		"has_permission": "payment_recovery.api.permission.has_app_permission",
# 	}
# ]

# The dock, the rail down the left of the desk, is a document rather than a hook. Author it in
# Manage Dock on a developer-mode site and press Export to App, and it is written to
# `payment_recovery/dock/payment_recovery/payment_recovery.json` for git to carry. An app that ships none has no
# rail: its sidebar gets a switcher in the header instead.
#
# A companion app, one that extends a host app rather than standing on its own, says so with
# `mount_on` on that same record, and its entries are appended to the host's rail. Mounting keeps
# the companion off the apps screen, so it takes precedence over any add_to_apps_screen above.

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/payment_recovery/css/payment_recovery.css"
# app_include_js = "/assets/payment_recovery/js/payment_recovery.js"

# include js, css files in header of web template
# web_include_css = "/assets/payment_recovery/css/payment_recovery.css"
# web_include_js = "/assets/payment_recovery/js/payment_recovery.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "payment_recovery/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_kanban_js = {"doctype" : "public/js/doctype_kanban.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "payment_recovery/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "payment_recovery.utils.jinja_methods",
# 	"filters": "payment_recovery.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "payment_recovery.install.before_install"
# after_install = "payment_recovery.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "payment_recovery.uninstall.before_uninstall"
# after_uninstall = "payment_recovery.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "payment_recovery.utils.before_app_install"
# after_app_install = "payment_recovery.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "payment_recovery.utils.before_app_uninstall"
# after_app_uninstall = "payment_recovery.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "payment_recovery.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "payment_recovery.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "payment_recovery.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["payment_recovery.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"payment_recovery.tasks.all"
# 	],
# 	"daily": [
# 		"payment_recovery.tasks.daily"
# 	],
# 	"hourly": [
# 		"payment_recovery.tasks.hourly"
# 	],
# 	"weekly": [
# 		"payment_recovery.tasks.weekly"
# 	],
# 	"monthly": [
# 		"payment_recovery.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "payment_recovery.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "payment_recovery.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "payment_recovery.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "payment_recovery.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["payment_recovery.utils.before_request"]
# after_request = ["payment_recovery.utils.after_request"]

# Job Events
# ----------
# before_job = ["payment_recovery.utils.before_job"]
# after_job = ["payment_recovery.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"payment_recovery.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []



# Payment Recovery Scheduler Registration

scheduler_events = globals().get("scheduler_events", {})

recovery_cron = scheduler_events.setdefault("cron", {})

recovery_jobs = recovery_cron.setdefault("*/15 * * * *", [])

if "payment_recovery.configuration.jobs.scheduled_recovery_cycle" not in recovery_jobs:
    recovery_jobs.append(
        "payment_recovery.configuration.jobs.scheduled_recovery_cycle"
    )


# Payment Recovery App Launcher

add_to_apps_screen = globals().get(
    "add_to_apps_screen", []
)

add_to_apps_screen = [
    app for app in add_to_apps_screen
    if app.get("name") != "payment_recovery"
]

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


# Enterprise Credit Approval Security

permission_query_conditions.update({
    "Credit Limit Request":
        "payment_recovery.credit.access.request_query",
})

has_permission["Credit Limit Request"] = (
    "payment_recovery.credit.access.request_permission"
)



# Temporary Credit Permission Controls

permission_query_conditions.update({
    "Temporary Credit Request":
        "payment_recovery.credit.access.temporary_request_query",
})

has_permission["Temporary Credit Request"] = (
    "payment_recovery.credit.access.request_permission"
)



# Credit Hold Permission Controls

permission_query_conditions.update({
    "Credit Hold Request":
        "payment_recovery.credit.access.hold_request_query",
})

has_permission["Credit Hold Request"] = (
    "payment_recovery.credit.access.request_permission"
)



# Credit Risk Register Security

permission_query_conditions.update({
    "Credit Risk Register":
        "payment_recovery.credit.access.risk_register_query",
})

has_permission["Credit Risk Register"] = (
    "payment_recovery.credit.access.request_permission"
)



# Independent Credit Risk Scheduler

scheduler_events.setdefault(
    "cron", {}
).setdefault(
    "5,20,35,50 * * * *", []
).append(
    "payment_recovery.configuration.jobs.scheduled_credit_cycle"
)


# PHASE 4 V2 INSTALLMENT SCHEDULER
scheduler_events.setdefault("cron", {}).setdefault(
    "*/15 * * * *", []
).append(
    "payment_recovery.configuration.jobs."
    "scheduled_installment_cycle"
)


# PHASE 4 V2 ADVANCED MATCHING SCHEDULER
scheduler_events.setdefault("cron", {}).setdefault(
    "5,20,35,50 * * * *", []
).append(
    "payment_recovery.configuration.jobs."
    "scheduled_matching_cycle"
)

# Advanced recovery native document scope.
for _dt, _query in {
    "Recovery Financial Review": "review_query",
    "Recurring Payment Agreement": "agreement_query",
    "Recovery Payment Instruction": "instruction_query",
    "Recovery Lifecycle Request": "lifecycle_query",
}.items():
    permission_query_conditions[_dt] = "payment_recovery.security.document_access." + _query
    has_permission[_dt] = "payment_recovery.security.document_access.document_permission"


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
    "payment_recovery.commitments.indexes.ensure_indexes",
]

after_migrate = [
    "payment_recovery.security.setup.ensure_master_permissions",
    "payment_recovery.commitments.indexes.ensure_indexes",
]

# Abort unsafe upgrades before metadata/DDL; preserve all legacy account keys.
before_migrate = ["payment_recovery.account_identity.preflight"]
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


# PR REUSABLE CUSTOMER SELECTOR

_existing_pr_assets = globals().get("app_include_js", [])

if isinstance(_existing_pr_assets, str):
    _existing_pr_assets = [_existing_pr_assets]

app_include_js = list(_existing_pr_assets)

_pr_selector_asset = (
    "/assets/payment_recovery/js/customer_selector.js"
)

if _pr_selector_asset not in app_include_js:
    app_include_js.append(_pr_selector_asset)

# Shared workspace controllers
app_include_js.append("/assets/payment_recovery/js/simple_recovery.js")
app_include_js.append("/assets/payment_recovery/js/workspace_panels.js")


# Scoped Payment Recovery design system
_pr_design_assets = globals().get("app_include_css", []) or []
if isinstance(_pr_design_assets, str):
    _pr_design_assets = [_pr_design_assets]
app_include_css = list(_pr_design_assets)
# Content-based CSS cache invalidation
import hashlib as _pr_hashlib
from pathlib import Path as _pr_Path

_pr_css_file = (
    _pr_Path(__file__).resolve().parent
    / "public"
    / "css"
    / "recovery_design.css"
)

_pr_css_version = _pr_hashlib.sha256(
    _pr_css_file.read_bytes()
).hexdigest()[:12]

_pr_css_url = (
    "/assets/payment_recovery/css/recovery_design.css"
    f"?v={_pr_css_version}"
)

if _pr_css_url not in app_include_css:
    app_include_css.append(_pr_css_url)

# PHASE 5 AUTOMATIC FORECAST SCHEDULER

_pr_forecast_job = (
    "payment_recovery.configuration.jobs."
    "scheduled_forecast_cycle"
)

_pr_forecast_jobs = scheduler_events.setdefault(
    "cron", {}
).setdefault("15 2 * * *", [])

if _pr_forecast_job not in _pr_forecast_jobs:
    _pr_forecast_jobs.append(_pr_forecast_job)

# PR SHARED ASSET VERSIONING V2

import hashlib as _pr_asset_hashlib
from pathlib import Path as _pr_AssetPath

_pr_public_root = (
    _pr_AssetPath(__file__).resolve().parent / "public"
)

def _pr_version_assets(assets):

    if isinstance(assets, str):
        assets = [assets]

    result = []
    prefix = "/assets/payment_recovery/"

    for url in assets or []:

        if not isinstance(url, str):
            result.append(url)
            continue

        base = url.split("?", 1)[0]

        if not base.startswith(prefix):
            if url not in result:
                result.append(url)
            continue

        relative = base[len(prefix):]
        source = _pr_public_root / relative

        if source.is_file():

            version = _pr_asset_hashlib.sha256(
                source.read_bytes()
            ).hexdigest()[:12]

            url = base + "?v=" + version

        if url not in result:
            result.append(url)

    return result

app_include_js = _pr_version_assets(
    globals().get("app_include_js", [])
)

app_include_css = _pr_version_assets(
    globals().get("app_include_css", [])
)

# PHASE 5 FORECAST DOCUMENT SECURITY

permission_query_conditions.update({
    "Recovery Target":
        "payment_recovery.forecasting.access.target_query",
    "Recovery Forecast Snapshot":
        "payment_recovery.forecasting.access.snapshot_query",
})

has_permission.update({
    "Recovery Target":
        "payment_recovery.forecasting.access.target_permission",
    "Recovery Forecast Snapshot":
        "payment_recovery.forecasting.access.snapshot_permission",
})

_pr_forecast_share_hook = (
    "payment_recovery.forecasting.access."
    "prevent_forecast_share"
)

_pr_share_hooks = doc_events.setdefault(
    "DocShare", {}
).setdefault("validate", [])

if _pr_forecast_share_hook not in _pr_share_hooks:
    _pr_share_hooks.append(_pr_forecast_share_hook)

# PHASE 5 SNAPSHOT RETENTION SCHEDULER

_pr_retention_job = (
    "payment_recovery.configuration.jobs."
    "scheduled_retention_cycle"
)

_pr_retention_jobs = scheduler_events.setdefault(
    "cron", {}
).setdefault("15 3 * * *", [])

if _pr_retention_job not in _pr_retention_jobs:
    _pr_retention_jobs.append(_pr_retention_job)

# Retention evidence is scoped independently of snapshot lifetime.
permission_query_conditions["Recovery Forecast Retention Event"] = (
    "payment_recovery.forecasting.access.retention_event_query"
)
has_permission["Recovery Forecast Retention Event"] = (
    "payment_recovery.forecasting.access.retention_event_permission"
)

for _pr_migration_hooks in (after_install, after_migrate):
    _pr_migration_hooks.append("payment_recovery.forecasting.indexes.ensure_indexes")

after_install.append("payment_recovery.patches.set_forecast_retention_default.execute")

# Phase 6 documents are separately configured; no automation is enabled here.
_pr_communication_queries = {
    'Recovery Communication Policy': 'policy_query',
    'Recovery Communication Template': 'template_query',
    'Recovery Contact Consent': 'consent_query',
    'Recovery Communication Message': 'message_query',
    'Recovery Communication Event': 'event_query',
    'Recovery Escalation Rule': 'escalation_rule_query',
    'Recovery Communication Rule': 'communication_rule_query',
    'Recovery Webhook Receipt': 'webhook_receipt_query',
    'Recovery Escalation': 'escalation_query',
    'Recovery Escalation Event': 'escalation_event_query',
}
for _pr_doctype, _pr_query in _pr_communication_queries.items():
    permission_query_conditions[_pr_doctype] = (
        'payment_recovery.communication.access.' + _pr_query
    )
    has_permission[_pr_doctype] = 'payment_recovery.communication.access.permission'

doc_events.setdefault('DocShare', {}).setdefault('validate', []).append(
    'payment_recovery.communication.access.prevent_share'
)

for _pr_migration_hooks in (after_install, after_migrate):
    _pr_migration_hooks.append('payment_recovery.communication.indexes.ensure_indexes')

scheduler_events.setdefault('cron',{}).setdefault('*/15 * * * *',[]).append(
    'payment_recovery.configuration.jobs.scheduled_communication_cycle'
)

# Dedicated master readers get Contact read/select only, constrained to every
# linked party being within current recovery scope; no contact sharing bypass.
permission_query_conditions['Contact']='payment_recovery.security.master_access.contact_query'
has_permission['Contact']='payment_recovery.security.master_access.contact_permission'

doctype_js=globals().get('doctype_js',{})
for _pr_communication_form in ('Customer Recovery Account','Customer Payment Commitment'):
    doctype_js[_pr_communication_form]='public/js/communication_actions.js'

# Phase 8 native configuration scope. Registry/API/jobs use explicit company
# context; remaining Desk/reference verification is required before release.
permission_query_conditions['Recovery Company Settings'] = 'payment_recovery.configuration.access.query'
has_permission['Recovery Company Settings'] = 'payment_recovery.configuration.access.permission'

# Phase 9 configuration/evidence are never shared or directly mutated as audits.
# Initial native acceptance passes; complete Phase 9 release gates remain open.
for _pr_sales_doctype, _pr_sales_query in {
    'Recovery Sales Policy': 'policy_query',
    'Recovery Sales Decision': 'decision_query',
    'Recovery Sales Exception': 'exception_query',
}.items():
    permission_query_conditions[_pr_sales_doctype] = 'payment_recovery.enforcement.access.' + _pr_sales_query
    has_permission[_pr_sales_doctype] = 'payment_recovery.enforcement.access.permission'
doc_events.setdefault('DocShare', {}).setdefault('validate', []).append(
    'payment_recovery.enforcement.access.prevent_share'
)
for _pr_sales_source in ('Sales Order', 'Delivery Note', 'Sales Invoice'):
    for _pr_sales_event, _pr_sales_handler in (
        ('before_submit', 'before_sales'), ('on_submit', 'after_sales'),
        ('before_update_after_submit', 'before_sales'), ('on_update_after_submit', 'after_sales'),
    ):
        doc_events.setdefault(_pr_sales_source, {}).setdefault(_pr_sales_event, []).append(
            'payment_recovery.enforcement.engine.' + _pr_sales_handler
        )
    doctype_js[_pr_sales_source] = 'public/js/sales_enforcement.js'

extend_doctype_class = globals().get('extend_doctype_class', {})
for _pr_sales_status_source in ('Sales Order', 'Delivery Note'):
    extend_doctype_class.setdefault(_pr_sales_status_source, []).append(
        'payment_recovery.enforcement.sales.SalesStatusEnforcementMixin'
    )
for _pr_migration_hooks in (after_install, after_migrate):
    _pr_migration_hooks.append('payment_recovery.enforcement.indexes.ensure_indexes')

# Durable aging health is internal, scoped and service-owned.
permission_query_conditions['Recovery Aging Health'] = 'payment_recovery.credit.aging_health.query'
has_permission['Recovery Aging Health'] = 'payment_recovery.credit.aging_health.permission'
