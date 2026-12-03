"""Idempotent financial lookup indexes for installation and upgrades."""

import frappe


INDEXES = (
    (
        "Customer Recovery Account",
        "pr_account_scope_idx",
        ("company", "customer"),
    ),
    (
        "Customer Payment Commitment",
        "pr_commitment_scope_idx",
        ("company", "customer", "commitment_status"),
    ),
    (
        "Recurring Payment Agreement",
        "pr_agreement_scope_idx",
        ("company", "customer", "agreement_status"),
    ),
    (
        "Recovery Payment Allocation",
        "pr_allocation_payment_idx",
        ("payment_entry", "allocation_status"),
    ),
    (
        "Recovery Payment Allocation",
        "pr_allocation_commitment_idx",
        ("commitment", "allocation_status"),
    ),
    (
        "Recovery Payment Instruction",
        "pr_instruction_parent_idx",
        ("recovery_account", "recurring_agreement", "instruction_status"),
    ),
)


def index_columns(doctype, index_name):
    """Return existing index columns in their actual database order."""

    table = "tab" + doctype

    rows = frappe.db.sql(
        """
        SELECT
            COLUMN_NAME AS column_name,
            SUB_PART AS prefix_length
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
          AND INDEX_NAME = %s
        ORDER BY SEQ_IN_INDEX
        """,
        (table, index_name),
        as_dict=True,
    )

    if any(row.prefix_length is not None for row in rows):
        frappe.throw(
            f"Unexpected prefix index: {doctype} / {index_name}"
        )

    return tuple(row.column_name for row in rows)


def validate_schema():
    """Validate all required columns before executing any index DDL."""

    for doctype, index_name, columns in INDEXES:

        table = "tab" + doctype

        rows = frappe.db.sql(
            """
            SELECT COLUMN_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_NAME = %s
            """,
            (table,),
            pluck=True,
        )

        missing = set(columns) - set(rows)

        if missing:
            frappe.throw(
                f"Cannot install financial index {index_name}: "
                f"missing columns {sorted(missing)}"
            )

        existing = index_columns(doctype, index_name)

        if existing and existing != columns:
            frappe.throw(
                f"Financial index definition mismatch: "
                f"{doctype} / {index_name}. "
                f"Expected {columns}, found {existing}."
            )


def inspect_indexes():
    """Read-only verification of the installed index definitions."""

    results = []

    for doctype, index_name, columns in INDEXES:

        existing = index_columns(doctype, index_name)

        results.append({
            "doctype": doctype,
            "index": index_name,
            "expected": list(columns),
            "actual": list(existing),
            "status": (
                "VALID" if existing == columns
                else "MISSING" if not existing
                else "MISMATCH"
            ),
        })

    return results


def ensure_indexes():
    """Ensure required indexes after app installation or migration.

    This function may execute DDL and must not be called within
    an application financial transaction.
    """

    validate_schema()

    created = []
    existing = []

    for doctype, index_name, columns in INDEXES:

        if index_columns(doctype, index_name) == columns:

            existing.append(index_name)

            continue

        frappe.db.add_index(
            doctype,
            list(columns),
            index_name=index_name,
        )

        if index_columns(doctype, index_name) != columns:

            frappe.throw(
                f"Financial index verification failed: {index_name}"
            )

        created.append(index_name)

    return {
        "status": "SUCCESS",
        "created": created,
        "existing": existing,
        "total": len(INDEXES),
    }
