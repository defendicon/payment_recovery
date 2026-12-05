"""Native QA metadata imports must never export/delete shared source files."""
from pathlib import Path

import frappe
from frappe.modules.import_file import import_file_by_path

from payment_recovery.tests.integration_forecasting import guard


def import_metadata(relative):
    guard()
    package = Path(__file__).resolve().parents[1] / 'payment_recovery'
    source = (package / relative).resolve()
    if (package not in source.parents or source.suffix != '.json'
            or source.relative_to(package).parts[0] not in ('report', 'page', 'workspace', 'sidebar')):
        raise RuntimeError('Only synthetic-site native application metadata may be imported')
    before = source.read_bytes()
    previous = frappe.flags.in_fixtures
    previous_import = frappe.flags.in_import
    try:
        # Supported fixture context prevents developer-mode workspace export and
        # after_delete hooks from mutating the shared application source tree.
        frappe.flags.in_fixtures = True
        import_file_by_path(str(source), force=True)
    finally:
        frappe.flags.in_fixtures = previous
        frappe.flags.in_import = previous_import
    if not source.exists() or source.read_bytes() != before:
        raise RuntimeError('Metadata import unexpectedly changed shared source')
