from __future__ import annotations

import unittest

import _path  # noqa: F401
from sqlite_snapshot_diff.diffing import diff_snapshots, should_fail


class DiffTests(unittest.TestCase):
    def test_diff_detects_schema_and_row_changes(self) -> None:
        before = {
            "source": {"kind": "sqlite", "path": "before.db"},
            "tables": {
                "users": {
                    "schema": {
                        "columns": [
                            {"name": "id", "type": "INTEGER", "nullable": True, "pk_position": 1},
                            {"name": "name", "type": "TEXT", "nullable": False, "pk_position": 0},
                        ]
                    },
                    "data": {
                        "row_count": 2,
                        "primary_key": ["id"],
                        "sample_hash": "a",
                        "row_index_complete": True,
                        "row_index": {
                            "1": {"id": 1, "name": "Alice"},
                            "2": {"id": 2, "name": "Bob"},
                        },
                    },
                }
            },
        }
        after = {
            "source": {"kind": "sqlite", "path": "after.db"},
            "tables": {
                "users": {
                    "schema": {
                        "columns": [
                            {"name": "id", "type": "INTEGER", "nullable": True, "pk_position": 1},
                            {"name": "name", "type": "TEXT", "nullable": False, "pk_position": 0},
                            {"name": "email", "type": "TEXT", "nullable": True, "pk_position": 0},
                        ]
                    },
                    "data": {
                        "row_count": 2,
                        "primary_key": ["id"],
                        "sample_hash": "b",
                        "row_index_complete": True,
                        "row_index": {
                            "1": {"id": 1, "name": "Alice", "email": "alice@example.com"},
                            "3": {"id": 3, "name": "Cara", "email": "cara@example.com"},
                        },
                    },
                }
            },
        }

        diff_result = diff_snapshots(before, after)
        users = diff_result["tables"]["changed"]["users"]

        self.assertTrue(diff_result["has_changes"])
        self.assertEqual(users["schema"]["added_columns"], ["email"])
        self.assertEqual(len(users["data"]["row_changes"]["added"]), 1)
        self.assertEqual(len(users["data"]["row_changes"]["removed"]), 1)
        self.assertEqual(len(users["data"]["row_changes"]["changed"]), 1)
        self.assertTrue(should_fail(diff_result, "any_changes"))
        self.assertTrue(should_fail(diff_result, "schema_changes"))
        self.assertTrue(should_fail(diff_result, "row_changes"))

    def test_diff_without_primary_key_falls_back_to_summary(self) -> None:
        before = {
            "tables": {
                "logs": {
                    "schema": {"columns": []},
                    "data": {
                        "row_count": 1,
                        "primary_key": [],
                        "sample_hash": "a",
                        "row_index_complete": False,
                    },
                }
            }
        }
        after = {
            "tables": {
                "logs": {
                    "schema": {"columns": []},
                    "data": {
                        "row_count": 2,
                        "primary_key": [],
                        "sample_hash": "b",
                        "row_index_complete": False,
                    },
                }
            }
        }

        diff_result = diff_snapshots(before, after)
        row_changes = diff_result["tables"]["changed"]["logs"]["data"]["row_changes"]
        self.assertEqual(row_changes["mode"], "summary_only")
