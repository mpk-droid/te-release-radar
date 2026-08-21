#!/usr/bin/env python3
"""Archive a weekly release radar post for future comparison."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import date, datetime
from pathlib import Path


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").exists():
            return parent
    raise RuntimeError("Could not find repo root")


def _milestone_records(milestones_path: Path) -> list[dict]:
    entries = json.loads(milestones_path.read_text())
    records: list[dict] = []
    for entry in entries:
        for ms in entry["milestones"]:
            records.append({
                "name": ms["name"],
                "date": ms["date"],
                "milestone_type": ms["milestone_type"],
                "fix_version_name": entry["fix_version_name"],
            })
    return records


def _parse_post_date(post_text: str) -> date:
    m = re.search(r"Weekly Release Status.*- (\w{3} \d{1,2}, \d{4})", post_text)
    if m:
        return datetime.strptime(m.group(1), "%b %d, %Y").date()
    return date.today()


def main() -> int:
    parser = argparse.ArgumentParser(description="Archive weekly release radar post")
    parser.add_argument("--post", type=Path, default=Path(".run/dry_run_output.txt"))
    parser.add_argument("--milestones", type=Path, default=Path(".run/milestones.built.json"))
    parser.add_argument("--pp-tasks", type=Path, default=Path(".run/pp_tasks_raw.json"))
    parser.add_argument("--channel", default="forum-aaiet-tooling-experience")
    parser.add_argument("--archive-dir", type=Path, default=Path("archive"))
    args = parser.parse_args()

    if not args.post.exists():
        print(f"ERROR: post file not found: {args.post}", file=sys.stderr)
        return 2
    if not args.milestones.exists():
        print(f"ERROR: milestones file not found: {args.milestones}", file=sys.stderr)
        return 2

    post_text = args.post.read_text()
    today = _parse_post_date(post_text)
    out_dir = args.archive_dir / today.isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(args.post, out_dir / "post.txt")
    shutil.copy2(args.milestones, out_dir / "milestones.json")
    if args.pp_tasks.exists():
        shutil.copy2(args.pp_tasks, out_dir / "pp_tasks_raw.json")

    metadata = {
        "today": today.isoformat(),
        "archived_at": datetime.now().isoformat(),
        "channel": args.channel,
        "milestones": _milestone_records(args.milestones),
    }
    (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")

    print(f"OK: archived to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
