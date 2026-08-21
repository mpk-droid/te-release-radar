from __future__ import annotations

import re
from collections import OrderedDict
from datetime import date, datetime

import httpx

from . import config
from .models import Milestone, Release

_MILESTONE_TYPES = {
    ("freeze", "planning"): "Planning Freeze",
    ("feature", "freeze"): "Feature Freeze",
    ("code", "freeze"): "Code Freeze",
    ("ga",): "Release",
}

_SUB_RELEASE_RE = re.compile(r"([\d.]+\s+\w+)\s+RHOAI")

# Deterministic release metadata for MCP-pulled milestones (releases 3.5, 3.6 only).
RELEASE_METADATA: dict[int, dict[str, str]] = {
    3358: {"release_name": "Red Hat AI 3.5", "shortname": "rhai-3.5"},
    3365: {"release_name": "Red Hat AI 3.6", "shortname": "rhai-3.6"},
}

RHAI_RELEASE_IDS = tuple(RELEASE_METADATA.keys())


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


def _extract_sub_release(task_name: str) -> str | None:
    m = _SUB_RELEASE_RE.match(task_name)
    return m.group(1).strip() if m else None


def _task_release_id(task: dict) -> int | None:
    for key in ("entity_id", "release_id", "entity"):
        val = task.get(key)
        if isinstance(val, int):
            return val
        if isinstance(val, dict) and isinstance(val.get("id"), int):
            return val["id"]
    return None


def normalize_pp_tasks(payload: object) -> list[dict]:
    """Extract a task list from a Product Pages MCP or API response."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("results", "data", "tasks", "items"):
            val = payload.get(key)
            if isinstance(val, list):
                return val
    raise ValueError("Could not find task list in Product Pages response")


def tasks_to_milestones_entries(
    tasks: list[dict],
    today: date | None = None,
    release_ids: tuple[int, ...] = RHAI_RELEASE_IDS,
) -> list[dict]:
    """Convert raw PP schedule tasks to milestones.json entries (deterministic)."""
    today = today or date.today()
    seen: set[tuple[str, date]] = set()
    grouped: OrderedDict[tuple[int, str], list[dict]] = OrderedDict()

    for task in tasks:
        rid = _task_release_id(task)
        if rid is None or rid not in release_ids:
            continue
        milestone_type = _is_rhoai_milestone(task)
        if not milestone_type:
            continue
        task_date = _parse_date(task["date_finish"])
        if task_date < today:
            continue
        name = task["name"]
        key = (name, task_date)
        if key in seen:
            continue
        seen.add(key)
        sub_release = _extract_sub_release(name)
        if not sub_release:
            continue
        fix_version = f"{sub_release} RHOAI RELEASE"
        grouped.setdefault((rid, fix_version), []).append({
            "name": name,
            "date": task_date.isoformat(),
            "milestone_type": milestone_type,
        })

    entries: list[dict] = []
    for (rid, fix_version), milestones in grouped.items():
        meta = RELEASE_METADATA[rid]
        milestones.sort(key=lambda m: m["date"])
        sub_release = fix_version.replace(" RHOAI RELEASE", "")
        rname = meta["release_name"]
        release_name = (
            f"{rname} {sub_release.split()[-1]}".strip()
            if " " in sub_release
            else rname
        )
        entries.append({
            "release_id": rid,
            "release_name": release_name,
            "shortname": meta["shortname"],
            "fix_version_name": fix_version,
            "milestones": milestones,
        })

    entries.sort(key=lambda e: e["milestones"][0]["date"] if e["milestones"] else "9999-99-99")
    return entries


def get_rhai_releases(client: httpx.Client) -> list[dict]:
    resp = client.get(
        "/api/v7/entities",
        params={"public_parent_id": config.RHAI_PRODUCT_ID, "kind": "release"},
    )
    resp.raise_for_status()
    releases = resp.json().get("data") or resp.json().get("result") or resp.json()
    if isinstance(releases, dict) and "data" in releases:
        releases = releases["data"]
    return [r for r in releases if r.get("id") != config.RHAI_ZSTREAM_ID]


def get_schedule_tasks(client: httpx.Client, release_id: int) -> list[dict]:
    resp = client.get(f"/api/v7/releases/{release_id}/schedule")
    resp.raise_for_status()
    data = resp.json()
    return data.get("result") or data.get("data") or data


def find_upcoming_milestones(tasks: list[dict], today: date | None = None) -> list[Milestone]:
    today = today or date.today()
    seen: set[tuple[str, date]] = set()
    candidates: list[Milestone] = []
    for task in tasks:
        milestone_type = _is_rhoai_milestone(task)
        if not milestone_type:
            continue
        task_date = _parse_date(task["date_finish"])
        if task_date < today:
            continue
        key = (task["name"], task_date)
        if key in seen:
            continue
        seen.add(key)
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


def resolve_releases(
    client: httpx.Client, today: date | None = None,
) -> list[tuple[Release, list[Milestone]]]:
    today = today or date.today()
    releases = get_rhai_releases(client)

    entries: list[tuple[Release, list[Milestone]]] = []
    for r in releases:
        rid = r.get("id") or r.get("entity", {}).get("id")
        if not rid:
            continue
        rname = r.get("name") or r.get("entity", {}).get("name", "")
        shortname = r.get("shortname") or r.get("entity", {}).get("shortname", "")

        tasks = get_schedule_tasks(client, rid)
        milestones = find_upcoming_milestones(tasks, today)

        grouped: OrderedDict[str, list[Milestone]] = OrderedDict()
        for ms in milestones:
            sub = _extract_sub_release(ms.name)
            if sub:
                grouped.setdefault(sub, []).append(ms)

        for sub_release, sub_milestones in grouped.items():
            fix_version = f"{sub_release} RHOAI RELEASE"
            release = Release(
                id=rid,
                name=f"{rname} {sub_release.split()[-1]}".strip() if " " in sub_release else rname,
                shortname=shortname,
                fix_version_name=fix_version,
            )
            entries.append((release, sub_milestones))

    entries.sort(key=lambda e: e[1][0].date if e[1] else date.max)
    return entries
