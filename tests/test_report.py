from __future__ import annotations

import unittest

import _path  # noqa: F401
from sqlite_snapshot_diff.report import render_diff, render_snapshot


class ReportTests(unittest.TestCase):
    def test_snapshot_markdown_contains_table_summary(self) -> None:
        snapshot = {
            "snapshot_version": 1,
            "generated_at": "2026-06-07T00:00:00+00:00",
            "source": {"kind": "csv", "path": "people.csv"},
            "tables": {
                "people": {
                    "schema": {
                        "columns": [
                            {"name": "id", "type": "INTEGER", "nullable": False, "pk_position": 1}
                        ]
                    },
                    "data": {
                        "row_count": 2,
                        "primary_key": ["id"],
                        "sample_hash": "abc",
                    },
                }
            },
        }

        markdown = render_snapshot(snapshot, "markdown")
        self.assertIn("# Snapshot Report", markdown)
        self.assertIn("### `people`", markdown)
        self.assertIn("`abc`", markdown)

    def test_diff_markdown_contains_changed_rows_section(self) -> None:
        diff_result = {
            "before": {"path": "before.json"},
            "after": {"path": "after.json"},
            "summary": {
                "added_tables": 0,
                "removed_tables": 0,
                "changed_tables": 1,
                "schema_changes": 0,
                "row_changes": 1,
            },
            "tables": {
                "added": [],
                "removed": [],
                "changed": {
                    "users": {
                        "schema": {
                            "has_changes": False,
                            "added_columns": [],
                            "removed_columns": [],
                            "changed_columns": [],
                            "column_order_changed": False,
                        },
                        "data": {
                            "has_changes": True,
                            "row_count": {"before": 1, "after": 2},
                            "row_changes": {
                                "mode": "primary_key",
                                "added": [{"key": "2", "row": {"id": 2}}],
                                "removed": [],
                                "changed": [],
                            },
                        },
                    }
                },
            },
        }

        markdown = render_diff(diff_result, "markdown")
        self.assertIn("# Diff Report", markdown)
        self.assertIn("#### Added Rows", markdown)
        self.assertIn("### `users`", markdown)
