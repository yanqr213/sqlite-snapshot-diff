"""Snapshot generation for SQLite databases and CSV folders."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Any, Iterable

from .config import SnapshotConfig
from .utils import hash_rows, normalize_value

SNAPSHOT_VERSION = 1


@dataclass
class TableSnapshot:
    schema: dict[str, Any]
    data: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "data": self.data,
        }


def create_snapshot(source: str, kind: str, config: SnapshotConfig) -> dict[str, Any]:
    if kind == "sqlite":
        tables = snapshot_sqlite(source, config)
    elif kind == "csv":
        tables = snapshot_csv_folder(source, config)
    else:
        raise ValueError(f"Unsupported kind: {kind}")

    return {
        "snapshot_version": SNAPSHOT_VERSION,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "source": {
            "kind": kind,
            "path": str(Path(source)),
        },
        "config": config.to_dict(),
        "tables": {name: table.to_dict() for name, table in sorted(tables.items())},
    }


def snapshot_sqlite(path: str, config: SnapshotConfig) -> dict[str, TableSnapshot]:
    db_path = Path(path)
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite file not found: {path}")

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        tables = {}
        for table_name in list_sqlite_tables(conn):
            tables[table_name] = snapshot_sqlite_table(conn, table_name, config)
        return tables
    finally:
        conn.close()


def list_sqlite_tables(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name NOT LIKE 'sqlite_%'
        ORDER BY name
        """
    ).fetchall()
    return [row[0] for row in rows]


def snapshot_sqlite_table(
    conn: sqlite3.Connection,
    table_name: str,
    config: SnapshotConfig,
) -> TableSnapshot:
    column_rows = conn.execute(f"PRAGMA table_info({quote_identifier(table_name)})").fetchall()
    columns = [
        {
            "name": row["name"],
            "type": (row["type"] or "").upper(),
            "nullable": not bool(row["notnull"]),
            "pk_position": int(row["pk"]),
        }
        for row in column_rows
    ]
    pk_columns = [column["name"] for column in sorted(columns, key=lambda item: item["pk_position"]) if column["pk_position"]]
    row_count = conn.execute(
        f"SELECT COUNT(*) FROM {quote_identifier(table_name)}"
    ).fetchone()[0]
    sample_rows = fetch_sqlite_rows(conn, table_name, columns, pk_columns, config.sample_rows)
    row_index = (
        build_row_index(
            fetch_sqlite_rows(conn, table_name, columns, pk_columns, config.row_diff_limit),
            pk_columns,
        )
        if pk_columns and row_count <= config.row_diff_limit
        else {}
    )
    data = {
        "row_count": row_count,
        "primary_key": pk_columns,
        "sample_hash": hash_rows(sample_rows),
        "sample_rows": sample_rows,
        "row_index": row_index,
        "row_index_complete": bool(pk_columns and row_count <= config.row_diff_limit),
    }
    schema = {
        "columns": columns,
    }
    return TableSnapshot(schema=schema, data=data)


def fetch_sqlite_rows(
    conn: sqlite3.Connection,
    table_name: str,
    columns: list[dict[str, Any]],
    pk_columns: list[str],
    limit: int,
) -> list[dict[str, Any]]:
    if limit <= 0:
        return []

    quoted_columns = ", ".join(quote_identifier(column["name"]) for column in columns)
    if pk_columns:
        order_by = ", ".join(quote_identifier(column) for column in pk_columns)
    else:
        order_by = "rowid"

    query = (
        f"SELECT {quoted_columns} "
        f"FROM {quote_identifier(table_name)} "
        f"ORDER BY {order_by} "
        f"LIMIT ?"
    )
    rows = conn.execute(query, (limit,)).fetchall()
    return [normalize_record(dict(row)) for row in rows]


def snapshot_csv_folder(path: str, config: SnapshotConfig) -> dict[str, TableSnapshot]:
    folder = Path(path)
    if not folder.exists():
        raise FileNotFoundError(f"CSV folder not found: {path}")
    if not folder.is_dir():
        raise NotADirectoryError(f"CSV source must be a directory: {path}")

    tables: dict[str, TableSnapshot] = {}
    for csv_path in sorted(folder.glob("*.csv")):
        table_name = csv_path.stem
        rows = read_csv_rows(csv_path, config)
        tables[table_name] = snapshot_csv_table(csv_path, rows, config)
    return tables


def read_csv_rows(path: Path, config: SnapshotConfig) -> list[dict[str, Any]]:
    with path.open("r", encoding=config.csv_encoding, newline="") as handle:
        reader = csv.DictReader(
            handle,
            delimiter=config.csv_delimiter,
            quotechar=config.csv_quotechar,
        )
        return [normalize_record(dict(row)) for row in reader]


def snapshot_csv_table(path: Path, rows: list[dict[str, Any]], config: SnapshotConfig) -> TableSnapshot:
    columns = infer_csv_columns(rows)
    pk_columns = infer_primary_key(rows, columns)
    sample_rows = rows[: config.sample_rows]
    row_index = (
        build_row_index(rows, pk_columns)
        if pk_columns and len(rows) <= config.row_diff_limit
        else {}
    )
    data = {
        "row_count": len(rows),
        "primary_key": pk_columns,
        "sample_hash": hash_rows(sample_rows),
        "sample_rows": sample_rows,
        "row_index": row_index,
        "row_index_complete": bool(pk_columns and len(rows) <= config.row_diff_limit),
    }
    schema = {
        "columns": columns,
        "csv_file": path.name,
    }
    return TableSnapshot(schema=schema, data=data)


def infer_csv_columns(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not rows:
        return []

    columns = []
    for name in rows[0].keys():
        values = [row.get(name) for row in rows]
        columns.append(
            {
                "name": name,
                "type": infer_type(values),
                "nullable": any(value in (None, "") for value in values),
                "pk_position": 0,
            }
        )
    return columns


def infer_type(values: Iterable[Any]) -> str:
    filtered = [value for value in values if value not in (None, "")]
    if not filtered:
        return "TEXT"

    if all(is_int_like(value) for value in filtered):
        return "INTEGER"
    if all(is_float_like(value) for value in filtered):
        return "REAL"
    return "TEXT"


def infer_primary_key(rows: list[dict[str, Any]], columns: list[dict[str, Any]]) -> list[str]:
    candidates = [column["name"] for column in columns]
    preferred = [name for name in ("id", "uuid", "key") if name in candidates]
    for name in preferred + candidates:
        values = [row.get(name) for row in rows]
        if values and all(value not in (None, "") for value in values) and len(values) == len(set(values)):
            for index, column in enumerate(columns, start=1):
                column["pk_position"] = index if column["name"] == name else 0
            return [name]
    return []


def build_row_index(rows: list[dict[str, Any]], pk_columns: list[str]) -> dict[str, dict[str, Any]]:
    index = {}
    for row in rows:
        key = make_pk_key(row, pk_columns)
        index[key] = row
    return index


def make_pk_key(row: dict[str, Any], pk_columns: list[str]) -> str:
    parts = [str(normalize_value(row.get(column))) for column in pk_columns]
    return "|".join(parts)


def normalize_record(row: dict[str, Any]) -> dict[str, Any]:
    return {key: normalize_value(value) for key, value in row.items()}


def quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def is_int_like(value: Any) -> bool:
    try:
        int(str(value))
        return True
    except (TypeError, ValueError):
        return False


def is_float_like(value: Any) -> bool:
    try:
        float(str(value))
        return True
    except (TypeError, ValueError):
        return False
