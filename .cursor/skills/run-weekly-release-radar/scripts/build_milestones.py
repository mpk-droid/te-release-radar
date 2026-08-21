#!/usr/bin/env python3
"""Build milestones.json from a saved Product Pages MCP response (deterministic)."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").exists():
            return parent
    raise RuntimeError("Could not find repo root (pyproject.toml)")


ROOT = _repo_root()
sys.path.insert(0, str(ROOT))

from src.product_pages import normalize_pp_tasks, tasks_to_milestones_entries  # noqa: E402


def _parse_today(value: str | None) -> date:
    if value:
        return date.fromisoformat(value)
    return date.today()


def _print_summary(entries: list[dict], today: date) -> None:
    print(f"Today: {today.isoformat()}")
    print(f"Entries: {len(entries)}")
    for entry in entries:
        print(f"\n{entry['fix_version_name']} (release_id={entry['release_id']})")
        for ms in entry["milestones"]:
            days = (date.fromisoformat(ms["date"]) - today).days
            print(f"  {ms['date']} ({days}d) — {ms['milestone_type']}: {ms['name']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert Product Pages MCP schedule tasks to milestones.json",
    )
    parser.add_argument("input", type=Path, help="Raw MCP response JSON file")
    parser.add_argument("-o", "--output", type=Path, default=Path("milestones.json"))
    parser.add_argument("--today", help="Filter date YYYY-MM-DD (default: today)")
    parser.add_argument("--summary", action="store_true", help="Print milestone summary")
    args = parser.parse_args(argv)

    today = _parse_today(args.today)
    payload = json.loads(args.input.read_text())
    tasks = normalize_pp_tasks(payload)
    entries = tasks_to_milestones_entries(tasks, today=today)

    if not entries:
        print("ERROR: No upcoming RHOAI milestones found in input.", file=sys.stderr)
        return 1

    args.output.write_text(json.dumps(entries, indent=2) + "\n")

    if args.summary:
        _print_summary(entries, today)
    else:
        print(f"Wrote {len(entries)} entries to {args.output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
