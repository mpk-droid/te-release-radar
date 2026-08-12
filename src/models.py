from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class Release:
    id: int
    name: str
    shortname: str
    fix_version_name: str


@dataclass
class Milestone:
    name: str
    date: date
    days_remaining: int
    milestone_type: str


@dataclass
class Feature:
    key: str
    summary: str
    color_status: str | None
    status_summary: str | None
    status: str
    contributors: list[str]
    url: str


@dataclass
class ReleaseReport:
    release: Release
    features: list[Feature] = field(default_factory=list)
    completion_done: int = 0
    completion_total: int = 0
    completion_pct: float = 0.0
    next_milestone: Milestone | None = None  # kept for compat
    milestones: list[Milestone] = field(default_factory=list)
