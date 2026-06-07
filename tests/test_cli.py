from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_snapshot_and_diff_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            temp = Path(tmpdir)
            before_db = temp / "before.db"
            after_db = temp / "after.db"
            before_snapshot = temp / "before.json"
            after_snapshot = temp / "after.json"
            report = temp / "report.md"

            self._create_db(before_db, [(1, "Alice"), (2, "Bob")])
            self._create_db(after_db, [(1, "Alice"), (3, "Cara")])

            snapshot_before = self._run(
                "snapshot", "--source", str(before_db), "--kind", "sqlite", "--output", str(before_snapshot)
            )
            snapshot_after = self._run(
                "snapshot", "--source", str(after_db), "--kind", "sqlite", "--output", str(after_snapshot)
            )
            diff_result = self._run(
                "diff",
                "--before",
                str(before_snapshot),
                "--after",
                str(after_snapshot),
                "--format",
                "markdown",
                "--output",
                str(report),
                "--fail-on",
                "row_changes",
                check=False,
            )

            self.assertEqual(snapshot_before.returncode, 0)
            self.assertEqual(snapshot_after.returncode, 0)
            self.assertEqual(diff_result.returncode, 1)
            self.assertTrue(report.exists())
            self.assertIn("# Diff Report", report.read_text(encoding="utf-8"))

            payload = json.loads(before_snapshot.read_text(encoding="utf-8"))
            self.assertIn("tables", payload)

    def test_init_config_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "config.json"
            result = self._run("init-config", "--output", str(output))
            self.assertEqual(result.returncode, 0)
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertIn("sample_rows", payload)

    def _run(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        command = [sys.executable, "-m", "sqlite_snapshot_diff", *args]
        result = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            env=self._env(),
        )
        if check and result.returncode != 0:
            raise AssertionError(f"Command failed: {result.args}\nstdout={result.stdout}\nstderr={result.stderr}")
        return result

    def _env(self) -> dict[str, str]:
        import os

        env = os.environ.copy()
        src_path = str(ROOT / "src")
        env["PYTHONPATH"] = src_path + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        return env

    def _create_db(self, path: Path, rows: list[tuple[int, str]]) -> None:
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
        conn.executemany("INSERT INTO users (id, name) VALUES (?, ?)", rows)
        conn.commit()
        conn.close()
