from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from . import config
from . import jira_client
from .models import Milestone, Release, ReleaseReport


def _load_milestones_file(path: str, today: date) -> list[tuple[Release, list[Milestone]]]:
    with open(path) as f:
        data = json.load(f)

    entries = []
    for entry in data:
        release = Release(
            id=entry["release_id"],
            name=entry["release_name"],
            shortname=entry.get("shortname", ""),
            fix_version_name=entry["fix_version_name"],
        )
        milestones = []
        for ms in entry["milestones"]:
            ms_date = date.fromisoformat(ms["date"])
            milestones.append(Milestone(
                name=ms["name"],
                date=ms_date,
                days_remaining=(ms_date - today).days,
                milestone_type=ms["milestone_type"],
            ))
        entries.append((release, milestones))
    return entries


def _resolve_releases_from_pp(today: date):
    from . import product_pages
    pp = product_pages._client()
    return product_pages.resolve_releases(pp, today=today)


def _milestones_candidates(explicit: str | None) -> list[str]:
    candidates = []
    if explicit:
        candidates.append(explicit)
    if config.MILESTONES_FILE:
        candidates.append(config.MILESTONES_FILE)
    candidates.extend([".run/milestones.built.json", "milestones.json"])
    return candidates


def load_release_entries(today: date, milestones_file: str | None = None) -> list[tuple[Release, list[Milestone]]]:
    """Load milestone data from file or Product Pages API."""
    for candidate in _milestones_candidates(milestones_file):
        path = Path(candidate)
        if path.is_file():
            return _load_milestones_file(str(path), today)

    if config.PP_API_TOKEN:
        return _resolve_releases_from_pp(today)

    raise RuntimeError(
        "No milestones available. Build .run/milestones.built.json, set MILESTONES_FILE, "
        "or configure PP_API_TOKEN."
    )


def build_reports(
    release_entries: list[tuple[Release, list[Milestone]]],
    jira_team: str,
    jira=None,
) -> list[ReleaseReport]:
    jira = jira or jira_client._client()
    reports: list[ReleaseReport] = []
    for release, milestones in release_entries:
        if not release:
            continue
        fv = release.fix_version_name
        features = jira_client.get_features(jira, fv, team=jira_team)
        done, total, pct = jira_client.compute_completion(features)
        reports.append(
            ReleaseReport(
                release=release,
                features=features,
                completion_done=done,
                completion_total=total,
                completion_pct=pct,
                next_milestone=milestones[0] if milestones else None,
                milestones=milestones,
            )
        )
    return reports
