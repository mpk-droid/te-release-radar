#!/usr/bin/env python3
"""Verify Product Pages MCP pull was saved and contains RHOAI schedule tasks."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").exists():
            return parent
    raise RuntimeError("Could not find repo root")


ROOT = _repo_root()
sys.path.insert(0, str(ROOT))

from src.product_pages import normalize_pp_tasks  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify MCP pull artifact")
    parser.add_argument(
        "input",
        type=Path,
        nargs="?",
        default=Path(".run/pp_tasks_raw.json"),
        help="Raw MCP response file (default: .run/pp_tasks_raw.json)",
    )
    args = parser.parse_args()

    if not args.input.exists():
        print(
            f"ERROR: MCP pull not found at {args.input}. "
            "Call list_schedule_tasks on productpages MCP and save the verbatim response.",
            file=sys.stderr,
        )
        return 2

    try:
        payload = json.loads(args.input.read_text())
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in MCP pull: {exc}", file=sys.stderr)
        return 2

    try:
        tasks = normalize_pp_tasks(payload)
    except ValueError as exc:
        print(f"ERROR: MCP response has no task list: {exc}", file=sys.stderr)
        return 2

    if not tasks:
        print("ERROR: MCP pull returned zero tasks.", file=sys.stderr)
        return 2

    rhoai = [t for t in tasks if "RHOAI" in t.get("name", "")]
    if not rhoai:
        print("ERROR: MCP pull has no RHOAI tasks. Check MCP query parameters.", file=sys.stderr)
        return 2

    missing = [t for t in rhoai if not t.get("date_finish")]
    if missing:
        print(
            f"ERROR: {len(missing)} RHOAI task(s) missing date_finish.",
            file=sys.stderr,
        )
        return 2

    milestone_tasks = [t for t in rhoai if t.get("flags")]
    if not milestone_tasks:
        print("ERROR: MCP pull has no RHOAI tasks with milestone flags.", file=sys.stderr)
        return 2

    print(f"OK: {len(rhoai)} RHOAI tasks in MCP pull ({args.input})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
