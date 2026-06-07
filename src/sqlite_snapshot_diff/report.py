"""Report rendering utilities."""

from __future__ import annotations

from typing import Any

from .utils import stable_json_dumps


def render_snapshot(snapshot: dict[str, Any], output_format: str) -> str:
    if output_format == "json":
        return stable_json_dumps(snapshot)
    if output_format == "markdown":
        return render_snapshot_markdown(snapshot)
    raise ValueError(f"Unsupported format: {output_format}")


def render_diff(diff_result: dict[str, Any], output_format: str) -> str:
    if output_format == "json":
        return stable_json_dumps(diff_result)
    if output_format == "markdown":
        return render_diff_markdown(diff_result)
    raise ValueError(f"Unsupported format: {output_format}")


def render_snapshot_markdown(snapshot: dict[str, Any]) -> str:
    lines = [
        "# Snapshot Report",
        "",
        f"- Source kind: `{snapshot['source']['kind']}`",
        f"- Source path: `{snapshot['source']['path']}`",
        f"- Snapshot version: `{snapshot['snapshot_version']}`",
        f"- Generated at: `{snapshot['generated_at']}`",
        "",
        "## Tables",
        "",
    ]
    tables = snapshot.get("tables", {})
    if not tables:
        lines.append("No tables found.")
        return "\n".join(lines) + "\n"

    for table_name, table in tables.items():
        data = table["data"]
        schema = table["schema"]
        lines.extend(
            [
                f"### `{table_name}`",
                "",
                f"- Row count: `{data['row_count']}`",
                f"- Primary key: `{', '.join(data['primary_key']) if data['primary_key'] else '(none)'}`",
                f"- Sample hash: `{data['sample_hash']}`",
                "",
                "| Column | Type | Nullable | PK Position |",
                "| --- | --- | --- | --- |",
            ]
        )
        for column in schema.get("columns", []):
            lines.append(
                f"| `{column['name']}` | `{column['type']}` | `{column['nullable']}` | `{column['pk_position']}` |"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def render_diff_markdown(diff_result: dict[str, Any]) -> str:
    summary = diff_result.get("summary", {})
    tables = diff_result.get("tables", {})
    changed = tables.get("changed", {})

    lines = [
        "# Diff Report",
        "",
        f"- Before: `{diff_result.get('before', {}).get('path', '')}`",
        f"- After: `{diff_result.get('after', {}).get('path', '')}`",
        f"- Added tables: `{summary.get('added_tables', 0)}`",
        f"- Removed tables: `{summary.get('removed_tables', 0)}`",
        f"- Changed tables: `{summary.get('changed_tables', 0)}`",
        f"- Schema changes: `{summary.get('schema_changes', 0)}`",
        f"- Row changes: `{summary.get('row_changes', 0)}`",
        "",
    ]

    if tables.get("added"):
        lines.extend(["## Added Tables", ""])
        for table_name in tables["added"]:
            lines.append(f"- `{table_name}`")
        lines.append("")

    if tables.get("removed"):
        lines.extend(["## Removed Tables", ""])
        for table_name in tables["removed"]:
            lines.append(f"- `{table_name}`")
        lines.append("")

    if changed:
        lines.extend(["## Changed Tables", ""])
        for table_name, table_diff in changed.items():
            lines.extend(render_changed_table_markdown(table_name, table_diff))
    elif not tables.get("added") and not tables.get("removed"):
        lines.extend(["No changes detected.", ""])

    return "\n".join(lines) + "\n"


def render_changed_table_markdown(table_name: str, table_diff: dict[str, Any]) -> list[str]:
    schema = table_diff["schema"]
    data = table_diff["data"]
    row_changes = data["row_changes"]

    lines = [
        f"### `{table_name}`",
        "",
        f"- Schema changed: `{schema['has_changes']}`",
        f"- Data changed: `{data['has_changes']}`",
        f"- Row count: `{data['row_count']['before']}` -> `{data['row_count']['after']}`",
        "",
    ]

    if schema["has_changes"]:
        if schema["added_columns"]:
            lines.append(f"- Added columns: `{', '.join(schema['added_columns'])}`")
        if schema["removed_columns"]:
            lines.append(f"- Removed columns: `{', '.join(schema['removed_columns'])}`")
        if schema["column_order_changed"]:
            lines.append("- Column order changed")
        for item in schema["changed_columns"]:
            lines.append(f"- Column changed: `{item['name']}`")
        lines.append("")

    if row_changes["mode"] == "primary_key":
        lines.append(
            f"- Row changes: `+{len(row_changes['added'])} / -{len(row_changes['removed'])} / ~{len(row_changes['changed'])}`"
        )
        lines.append("")
        if row_changes["added"]:
            lines.append("#### Added Rows")
            lines.append("")
            for item in row_changes["added"][:10]:
                lines.append(f"- `{item['key']}`: `{item['row']}`")
            lines.append("")
        if row_changes["removed"]:
            lines.append("#### Removed Rows")
            lines.append("")
            for item in row_changes["removed"][:10]:
                lines.append(f"- `{item['key']}`: `{item['row']}`")
            lines.append("")
        if row_changes["changed"]:
            lines.append("#### Changed Rows")
            lines.append("")
            for item in row_changes["changed"][:10]:
                lines.append(f"- `{item['key']}` changed columns: `{', '.join(item['changed_columns'].keys())}`")
            lines.append("")
    else:
        lines.extend(
            [
                "- Row changes: summary only",
                "",
            ]
        )

    return lines
