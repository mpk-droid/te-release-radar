from __future__ import annotations

import re
from datetime import date, datetime

import httpx

from . import config
from .models import Milestone, Release

_MILESTONE_TYPES = {
    ("freeze", "planning"): "Planning Freeze",
    ("feature", "freeze"): "Feature Freeze",
    ("code", "freeze"): "Code Freeze",
}


def _client() -> httpx.Client:
    headers = {"Authorization": f"Bearer {config.PP_API_TOKEN}"}
    return httpx.Client(base_url=config.PP_BASE_URL, headers=headers, timeout=30)


def _is_rhoai_milestone(task: dict) -> str | None:
    flags = set(task.get("flags", []))
    name = task.get("name", "")
    if "RHOAI" not in name:
        return None
    for flag_combo, label in _MILESTONE_TYPES.items():
        if flags >= set(flag_combo):
            return label
    return None


def _parse_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def _extract_version_label(release_name: str) -> str:
    m = re.search(r"(\d+\.\d+)", release_name)
    return m.group(1) if m else release_name


def get_rhai_releases(client: httpx.Client) -> list[dict]:
    resp = client.get(
        "/api/v1/entities",
        params={"public_parent_id": config.RHAI_PRODUCT_ID, "kind": "release"},
    )
    resp.raise_for_status()
    releases = resp.json().get("data") or resp.json().get("result") or resp.json()
    if isinstance(releases, dict) and "data" in releases:
        releases = releases["data"]
    return [r for r in releases if r.get("id") != config.RHAI_ZSTREAM_ID]


def get_schedule_tasks(client: httpx.Client, release_id: int) -> list[dict]:
    resp = client.get(f"/api/v1/releases/{release_id}/schedule")
    resp.raise_for_status()
    data = resp.json()
    return data.get("result") or data.get("data") or data


def find_next_rhoai_milestone(tasks: list[dict], today: date | None = None) -> Milestone | None:
    milestones = find_upcoming_milestones(tasks, today)
    return milestones[0] if milestones else None


def find_upcoming_milestones(tasks: list[dict], today: date | None = None) -> list[Milestone]:
    today = today or date.today()
    candidates: list[Milestone] = []
    for task in tasks:
        milestone_type = _is_rhoai_milestone(task)
        if not milestone_type:
            continue
        task_date = _parse_date(task["date_finish"])
        if task_date < today:
            continue
        days_remaining = (task_date - today).days
        candidates.append(
            Milestone(
                name=task["name"],
                date=task_date,
                days_remaining=days_remaining,
                milestone_type=milestone_type,
            )
        )
    candidates.sort(key=lambda m: m.date)
    return candidates


def find_next_rhoai_release_date(tasks: list[dict], today: date | None = None) -> date | None:
    today = today or date.today()
    ga_dates: list[date] = []
    for task in tasks:
        flags = set(task.get("flags", []))
        name = task.get("name", "")
        if "RHOAI" in name and ("ga" in flags or "launch" in flags):
            d = _parse_date(task["date_finish"])
            if d >= today:
                ga_dates.append(d)
    return min(ga_dates) if ga_dates else None


def resolve_current_and_next(
    client: httpx.Client, today: date | None = None
) -> tuple[Release | None, str | None, Release | None, str | None]:
    today = today or date.today()
    releases = get_rhai_releases(client)

    scored: list[tuple[date, dict, str, list[dict]]] = []
    for r in releases:
        rid = r.get("id") or r.get("entity", {}).get("id")
        if not rid:
            continue
        rname = r.get("name") or r.get("entity", {}).get("name", "")
        tasks = get_schedule_tasks(client, rid)
        next_ga = find_next_rhoai_release_date(tasks, today)
        if next_ga:
            scored.append((next_ga, r, rname, tasks))

    if not scored:
        return None, None, None, None

    scored.sort(key=lambda x: x[0])

    current_ga, current_raw, current_name, _ = scored[0]
    current_id = current_raw.get("id") or current_raw.get("entity", {}).get("id")
    current_shortname = current_raw.get("shortname") or current_raw.get("entity", {}).get("shortname", "")
    current_version = _extract_version_label(current_name)

    current_release_tasks = get_schedule_tasks(client, current_id)
    current_fix_version = _determine_fix_version(current_release_tasks, today)

    current = Release(
        id=current_id,
        name=current_name,
        shortname=current_shortname,
        fix_version_name=current_fix_version or f"{current_version} GA RHOAI RELEASE",
    )

    next_release = None
    next_fix_version = None
    if len(scored) > 1:
        _, next_raw, next_name, next_tasks = scored[1]
        next_id = next_raw.get("id") or next_raw.get("entity", {}).get("id")
        next_shortname = next_raw.get("shortname") or next_raw.get("entity", {}).get("shortname", "")
        next_version = _extract_version_label(next_name)
        next_fv = _determine_fix_version(next_tasks, today)
        next_release = Release(
            id=next_id,
            name=next_name,
            shortname=next_shortname,
            fix_version_name=next_fv or f"{next_version} EA1 RHOAI RELEASE",
        )
        next_fix_version = next_release.fix_version_name

    return current, current.fix_version_name, next_release, next_fix_version


def _determine_fix_version(tasks: list[dict], today: date) -> str | None:
    rhoai_releases: list[tuple[date, str]] = []
    for task in tasks:
        name = task.get("name", "")
        flags = set(task.get("flags", []))
        if "RHOAI" in name and "RELEASE" in name and ("ga" in flags or "launch" in flags):
            d = _parse_date(task["date_finish"])
            if d >= today:
                rhoai_releases.append((d, name))
    if not rhoai_releases:
        return None
    rhoai_releases.sort(key=lambda x: x[0])
    nearest_name = rhoai_releases[0][1]
    return nearest_name.strip()
