#!/usr/bin/env python3
"""Validate dry-run output and compare with the most recent archived post."""

from __future__ import annotations

import argparse
import json
import re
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
    records.sort(key=lambda r: (r["date"], r["name"]))
    return records


def _previous_archive(archive_root: Path, before: date) -> Path | None:
    """Latest archive strictly before the given post date."""
    if not archive_root.exists():
        return None
    candidates = []
    for d in archive_root.iterdir():
        if not d.is_dir() or not (d / "metadata.json").exists():
            continue
        try:
            archive_date = date.fromisoformat(d.name)
        except ValueError:
            continue
        if archive_date < before:
            candidates.append((archive_date, d))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def _parse_post_date(post_text: str) -> date | None:
    m = re.search(r"Weekly Release Status.*- (\w{3} \d{1,2}, \d{4})", post_text)
    if not m:
        return None
    return datetime.strptime(m.group(1), "%b %d, %Y").date()


def _norm_name(name: str) -> str:
    return name.upper().strip()


def validate(
    post_path: Path,
    milestones_path: Path,
    archive_root: Path,
    today: date | None = None,
) -> tuple[list[str], list[str]]:
    today = today or date.today()
    errors: list[str] = []
    warnings: list[str] = []

    if not post_path.exists():
        errors.append(f"Dry-run output missing: {post_path}")
        return errors, warnings

    if not milestones_path.exists():
        errors.append(f"Built milestones missing: {milestones_path}")
        return errors, warnings

    post_text = post_path.read_text()
    records = _milestone_records(milestones_path)

    if "Weekly Release Status" not in post_text:
        errors.append("Post missing title: 'Weekly Release Status'")
    if "```" not in post_text:
        errors.append("Post missing timeline code block")
    if "DRY RUN" not in post_text and "Posted via" not in post_text:
        warnings.append("Post does not look like a dry-run or live post output")

    types = {r["milestone_type"] for r in records}
    if not any("Freeze" in t for t in types):
        errors.append(
            "No freeze milestones in built data (Code/Planning/Feature Freeze). "
            "Likely used Jira dates instead of Product Pages MCP."
        )
    if "Release" not in types:
        errors.append("No Release milestones in built data")

    post_date = _parse_post_date(post_text)
    if post_date and post_date != today:
        warnings.append(f"Post date {post_date} differs from today {today}")

    freeze_in_post = sum(1 for line in post_text.splitlines() if "Freeze" in line and line.startswith("*"))
    if freeze_in_post == 0:
        errors.append("Rendered post has no freeze milestone lines")

    archive_dir = _previous_archive(archive_root, before=today)
    if archive_dir is None:
        errors.append(
            f"No prior archive found in {archive_root} before {today.isoformat()}. "
            "Import last week's post into archive/YYYY-MM-DD/ before validating."
        )
        return errors, warnings

    prev_meta = json.loads((archive_dir / "metadata.json").read_text())
    print(f"Comparing against archive: {archive_dir.name}", file=sys.stderr)
    prev_by_name = {_norm_name(m["name"]): m for m in prev_meta.get("milestones", [])}
    prev_post_date = date.fromisoformat(prev_meta["today"])

    for rec in records:
        prev = prev_by_name.get(_norm_name(rec["name"]))
        if not prev:
            continue
        if prev["date"] != rec["date"]:
            delta = abs(
                (date.fromisoformat(rec["date"]) - date.fromisoformat(prev["date"])).days
            )
            msg = (
                f"Milestone date changed for {rec['name']}: "
                f"{prev['date']} (archive {prev_post_date}) → {rec['date']}"
            )
            if delta <= 1:
                warnings.append(msg + " (≤1 day — likely Product Pages update)")
            else:
                warnings.append(msg + " (Product Pages schedule update)")

    # Countdown sanity: compare same milestone's days-remaining in post text
    for rec in records:
        prev = prev_by_name.get(_norm_name(rec["name"]))
        if not prev:
            continue
        prev_days = (date.fromisoformat(prev["date"]) - prev_post_date).days
        new_days = (date.fromisoformat(rec["date"]) - today).days
        elapsed = (today - prev_post_date).days
        expected = prev_days - elapsed
        if abs(new_days - expected) > 1:
            warnings.append(
                f"Countdown drift for {rec['name']}: expected ~{expected}d, got {new_days}d "
                f"(prev {prev_days}d on {prev_post_date}, elapsed {elapsed}d)"
            )

    prev_freeze_names = {
        _norm_name(m["name"]) for m in prev_meta.get("milestones", [])
        if "Freeze" in m.get("milestone_type", "")
    }
    current_freeze_names = {
        _norm_name(r["name"]) for r in records if "Freeze" in r["milestone_type"]
    }
    still_upcoming_prev_freezes = {
        n for n in prev_freeze_names
        if date.fromisoformat(prev_by_name[n]["date"]) >= today
    }
    missing_freezes = still_upcoming_prev_freezes - current_freeze_names
    if missing_freezes:
        errors.append(
            "Upcoming freeze milestones from last post are missing: "
            + ", ".join(sorted(missing_freezes))
        )

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate weekly release radar output")
    parser.add_argument(
        "--post",
        type=Path,
        default=Path(".run/dry_run_output.txt"),
        help="Dry-run output file",
    )
    parser.add_argument(
        "--milestones",
        type=Path,
        default=Path(".run/milestones.built.json"),
        help="Built milestones file",
    )
    parser.add_argument(
        "--archive-dir",
        type=Path,
        default=Path("archive"),
        help="Archive root directory",
    )
    parser.add_argument(
        "--stamp",
        type=Path,
        default=Path(".run/validation.passed"),
        help="Write pass stamp on success",
    )
    parser.add_argument("--today", help="Override today YYYY-MM-DD")
    args = parser.parse_args()

    today = date.fromisoformat(args.today) if args.today else date.today()
    errors, warnings = validate(args.post, args.milestones, args.archive_dir, today=today)

    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)

    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        if args.stamp.exists():
            args.stamp.unlink()
        return 2

    args.stamp.write_text(
        json.dumps({"validated_at": datetime.now().isoformat(), "today": today.isoformat()}, indent=2) + "\n"
    )
    print(f"OK: validation passed ({args.stamp})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
