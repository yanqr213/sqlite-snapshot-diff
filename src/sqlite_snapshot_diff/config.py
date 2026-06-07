"""Configuration helpers."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Dict


@dataclass(frozen=True)
class SnapshotConfig:
    sample_rows: int = 50
    row_diff_limit: int = 5000
    csv_encoding: str = "utf-8-sig"
    csv_delimiter: str = ","
    csv_quotechar: str = '"'

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def default_config() -> SnapshotConfig:
    return SnapshotConfig()


def load_config(path: str | None) -> SnapshotConfig:
    if not path:
        return default_config()

    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    base = default_config().to_dict()
    base.update(payload)
    return SnapshotConfig(**base)


def write_default_config(path: str) -> None:
    config = default_config().to_dict()
    Path(path).write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
