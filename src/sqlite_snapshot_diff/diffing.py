"""Diff algorithms for snapshots."""

from __future__ import annotations

from typing import Any


def diff_snapshots(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    before_tables = before.get("tables", {})
    after_tables = after.get("tables", {})

    before_names = set(before_tables)
    after_names = set(after_tables)

    added_tables = sorted(after_names - before_names)
    removed_tables = sorted(before_names - after_names)
    common_tables = sorted(before_names & after_names)

    changed_tables = {}
    summary = {
        "added_tables": len(added_tables),
        "removed_tables": len(removed_tables),
        "changed_tables": 0,
        "schema_changes": 0,
        "row_changes": 0,
    }

    for table_name in common_tables:
        table_diff = diff_table(before_tables[table_name], after_tables[table_name])
        if table_diff["has_changes"]:
            changed_tables[table_name] = table_diff
            summary["changed_tables"] += 1
            summary["schema_changes"] += int(table_diff["schema"]["has_changes"])
            summary["row_changes"] += int(table_diff["data"]["has_changes"])

    return {
        "snapshot_version": 1,
        "before": before.get("source", {}),
        "after": after.get("source", {}),
        "summary": summary,
        "tables": {
            "added": added_tables,
            "removed": removed_tables,
            "changed": changed_tables,
        },
        "has_changes": bool(
            added_tables
            or removed_tables
            or changed_tables
        ),
    }


def diff_table(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    schema_diff = diff_schema(
        before.get("schema", {}).get("columns", []),
        after.get("schema", {}).get("columns", []),
    )
    data_diff = diff_data(before.get("data", {}), after.get("data", {}))
    return {
        "has_changes": schema_diff["has_changes"] or data_diff["has_changes"],
        "schema": schema_diff,
        "data": data_diff,
    }


def diff_schema(before_columns: list[dict[str, Any]], after_columns: list[dict[str, Any]]) -> dict[str, Any]:
    before_map = {column["name"]: column for column in before_columns}
    after_map = {column["name"]: column for column in after_columns}
    before_names = set(before_map)
    after_names = set(after_map)

    added = sorted(after_names - before_names)
    removed = sorted(before_names - after_names)
    changed = []

    for name in sorted(before_names & after_names):
        before_column = before_map[name]
        after_column = after_map[name]
        details = {}
        for field in ("type", "nullable", "pk_position"):
            if before_column.get(field) != after_column.get(field):
                details[field] = {
                    "before": before_column.get(field),
                    "after": after_column.get(field),
                }
        if details:
            changed.append({"name": name, "changes": details})

    before_order = [column["name"] for column in before_columns]
    after_order = [column["name"] for column in after_columns]
    order_changed = before_order != after_order

    return {
        "has_changes": bool(added or removed or changed or order_changed),
        "added_columns": added,
        "removed_columns": removed,
        "changed_columns": changed,
        "column_order_changed": order_changed,
        "before_order": before_order,
        "after_order": after_order,
    }


def diff_data(before_data: dict[str, Any], after_data: dict[str, Any]) -> dict[str, Any]:
    row_count_before = before_data.get("row_count", 0)
    row_count_after = after_data.get("row_count", 0)
    sample_hash_before = before_data.get("sample_hash")
    sample_hash_after = after_data.get("sample_hash")

    pk_before = before_data.get("primary_key", [])
    pk_after = after_data.get("primary_key", [])
    can_row_diff = (
        bool(pk_before)
        and pk_before == pk_after
        and before_data.get("row_index_complete")
        and after_data.get("row_index_complete")
    )

    if can_row_diff:
        row_changes = diff_row_index(
            before_data.get("row_index", {}),
            after_data.get("row_index", {}),
        )
    else:
        row_changes = {
            "mode": "summary_only",
            "added": [],
            "removed": [],
            "changed": [],
        }

    has_summary_change = row_count_before != row_count_after or sample_hash_before != sample_hash_after
    has_row_change = bool(
        row_changes["added"]
        or row_changes["removed"]
        or row_changes["changed"]
    )

    return {
        "has_changes": has_summary_change or has_row_change,
        "row_count": {
            "before": row_count_before,
            "after": row_count_after,
        },
        "sample_hash": {
            "before": sample_hash_before,
            "after": sample_hash_after,
        },
        "primary_key": {
            "before": pk_before,
            "after": pk_after,
        },
        "row_changes": row_changes,
    }


def diff_row_index(
    before_index: dict[str, dict[str, Any]],
    after_index: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    before_keys = set(before_index)
    after_keys = set(after_index)
    added_keys = sorted(after_keys - before_keys)
    removed_keys = sorted(before_keys - after_keys)
    changed_rows = []

    for key in sorted(before_keys & after_keys):
        before_row = before_index[key]
        after_row = after_index[key]
        changes = diff_row(before_row, after_row)
        if changes:
            changed_rows.append(
                {
                    "key": key,
                    "before": before_row,
                    "after": after_row,
                    "changed_columns": changes,
                }
            )

    return {
        "mode": "primary_key",
        "added": [{"key": key, "row": after_index[key]} for key in added_keys],
        "removed": [{"key": key, "row": before_index[key]} for key in removed_keys],
        "changed": changed_rows,
    }


def diff_row(before_row: dict[str, Any], after_row: dict[str, Any]) -> dict[str, dict[str, Any]]:
    changes = {}
    for key in sorted(set(before_row) | set(after_row)):
        before_value = before_row.get(key)
        after_value = after_row.get(key)
        if before_value != after_value:
            changes[key] = {
                "before": before_value,
                "after": after_value,
            }
    return changes


def should_fail(diff_result: dict[str, Any], fail_on: str) -> bool:
    if fail_on == "none":
        return False
    if fail_on == "any_changes":
        return bool(diff_result.get("has_changes"))
    if fail_on == "table_changes":
        tables = diff_result.get("tables", {})
        return bool(tables.get("added") or tables.get("removed"))
    if fail_on == "schema_changes":
        return diff_result.get("summary", {}).get("schema_changes", 0) > 0
    if fail_on == "row_changes":
        return diff_result.get("summary", {}).get("row_changes", 0) > 0
    raise ValueError(f"Unsupported fail-on value: {fail_on}")
