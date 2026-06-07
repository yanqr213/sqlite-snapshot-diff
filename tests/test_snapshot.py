from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

import _path  # noqa: F401
from sqlite_snapshot_diff.config import SnapshotConfig
from sqlite_snapshot_diff.snapshot import create_snapshot


class SnapshotTests(unittest.TestCase):
    def test_sqlite_snapshot_contains_schema_and_data_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "demo.db"
            conn = sqlite3.connect(db_path)
            conn.execute(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    age INTEGER
                )
                """
            )
            conn.executemany(
                "INSERT INTO users (id, name, age) VALUES (?, ?, ?)",
                [(1, "Alice", 30), (2, "Bob", 31)],
            )
            conn.commit()
            conn.close()

            snapshot = create_snapshot(str(db_path), "sqlite", SnapshotConfig(sample_rows=10, row_diff_limit=100))

        users = snapshot["tables"]["users"]
        self.assertEqual(users["data"]["row_count"], 2)
        self.assertEqual(users["data"]["primary_key"], ["id"])
        self.assertTrue(users["data"]["row_index_complete"])
        self.assertEqual(users["schema"]["columns"][1]["nullable"], False)

    def test_csv_snapshot_infers_primary_key_and_types(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "people.csv").write_text(
                "id,name,score\n1,Alice,10\n2,Bob,12\n",
                encoding="utf-8",
            )

            snapshot = create_snapshot(str(folder), "csv", SnapshotConfig())

        people = snapshot["tables"]["people"]
        self.assertEqual(people["data"]["primary_key"], ["id"])
        self.assertEqual(people["data"]["row_count"], 2)
        self.assertEqual(people["schema"]["columns"][2]["type"], "INTEGER")
