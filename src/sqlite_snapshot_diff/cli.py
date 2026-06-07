"""Command-line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import load_config, write_default_config
from .diffing import diff_snapshots, should_fail
from .report import render_diff, render_snapshot
from .snapshot import create_snapshot
from .utils import ensure_parent_dir, stable_json_dumps


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sqlite-snapshot-diff",
        description="Create snapshots from SQLite or CSV and compare drift reports.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-config", help="Write a default config file.")
    init_parser.add_argument("--output", default="sqlite-snapshot-diff.json")

    snapshot_parser = subparsers.add_parser("snapshot", help="Create a snapshot from a source.")
    snapshot_parser.add_argument("--source", required=True)
    snapshot_parser.add_argument("--kind", required=True, choices=["sqlite", "csv"])
    snapshot_parser.add_argument("--config")
    snapshot_parser.add_argument("--format", default="json", choices=["json", "markdown"])
    snapshot_parser.add_argument("--output")

    inspect_parser = subparsers.add_parser("inspect", help="Inspect an existing snapshot.")
    inspect_parser.add_argument("--snapshot", required=True)
    inspect_parser.add_argument("--format", default="json", choices=["json", "markdown"])
    inspect_parser.add_argument("--output")

    diff_parser = subparsers.add_parser("diff", help="Diff two snapshot files.")
    diff_parser.add_argument("--before", required=True)
    diff_parser.add_argument("--after", required=True)
    diff_parser.add_argument("--format", default="json", choices=["json", "markdown"])
    diff_parser.add_argument("--output")
    diff_parser.add_argument(
        "--fail-on",
        default="none",
        choices=["none", "schema_changes", "row_changes", "table_changes", "any_changes"],
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "init-config":
            write_default_config(args.output)
            print(f"Wrote config to {args.output}")
            return 0

        if args.command == "snapshot":
            config = load_config(args.config)
            snapshot = create_snapshot(args.source, args.kind, config)
            content = render_snapshot(snapshot, args.format)
            write_output(content, args.output)
            return 0

        if args.command == "inspect":
            snapshot = load_json_file(args.snapshot)
            content = render_snapshot(snapshot, args.format)
            write_output(content, args.output)
            return 0

        if args.command == "diff":
            before = load_json_file(args.before)
            after = load_json_file(args.after)
            diff_result = diff_snapshots(before, after)
            content = render_diff(diff_result, args.format)
            write_output(content, args.output)
            return 1 if should_fail(diff_result, args.fail_on) else 0

        parser.error("Unknown command")
        return 2
    except Exception as exc:  # pragma: no cover
        print(f"Error: {exc}", file=sys.stderr)
        return 2


def load_json_file(path: str) -> dict:
    import json

    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_output(content: str, output: str | None) -> None:
    if output:
        ensure_parent_dir(output)
        Path(output).write_text(content, encoding="utf-8")
    else:
        sys.stdout.write(content)


if __name__ == "__main__":
    raise SystemExit(main())
