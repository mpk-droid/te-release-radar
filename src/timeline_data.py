from __future__ import annotations

import re
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import date

from .models import Feature, ReleaseReport, TICKET_MILESTONE_TYPES

SLACK_MAX_DATE_POSITIONS = 3
WEB_MAX_DATE_POSITIONS = 7


def build_milestone_label(milestone_name: str, milestone_type: str) -> str:
    m = re.match(r"([\d.]+\s+\w+)", milestone_name.replace("RHOAI", "").strip())
    if m:
        version_label = m.group(1).strip()
    else:
        version_label = milestone_name.replace(" RHOAI RELEASE", "")
    version_words = version_label.split()
    type_words = milestone_type.split()
    if version_words and type_words and version_words[-1].lower() == type_words[0].lower():
        return f"{version_label} {' '.join(type_words[1:])}"
    return f"{version_label} {milestone_type}"


@dataclass
class TimelineTicket:
    key: str
    url: str
    color_status: str | None
    status: str
    contributor_first: str


@dataclass
class TimelineMilestone:
    label: str
    milestone_type: str
    tickets: list[TimelineTicket] = field(default_factory=list)


@dataclass
class TimelineDateGroup:
    date: date
    days_from_previous: int
    milestones: list[TimelineMilestone] = field(default_factory=list)


@dataclass
class MilestoneDetail:
    label: str
    milestone_date: date
    days_remaining: int
    features: list[Feature]


@dataclass
class TimelineView:
    today: date
    timezone_label: str
    merge_today: bool = False
    today_milestones: list[TimelineMilestone] = field(default_factory=list)
    date_groups: list[TimelineDateGroup] = field(default_factory=list)
    milestone_details: list[MilestoneDetail] = field(default_factory=list)


@dataclass
class CalendarView:
    today: date
    timezone_label: str
    milestones_by_date: dict[date, list[TimelineMilestone]] = field(default_factory=dict)
    months: list[tuple[int, int]] = field(default_factory=list)
    milestone_details: list[MilestoneDetail] = field(default_factory=list)


def _group_milestones(
    reports: list[ReleaseReport],
) -> OrderedDict[date, list[TimelineMilestone]]:
    all_ms: list[tuple[date, str, str, list[TimelineTicket]]] = []
    for report in reports:
        for ms in report.milestones:
            label = build_milestone_label(ms.name, ms.milestone_type)
            tickets = _tickets_for_milestone(report, ms.milestone_type)
            all_ms.append((ms.date, label, ms.milestone_type, tickets))

    grouped: OrderedDict[date, list[TimelineMilestone]] = OrderedDict()
    for ms_date, label, milestone_type, tickets in sorted(all_ms, key=lambda item: item[0]):
        grouped.setdefault(ms_date, []).append(
            TimelineMilestone(label=label, milestone_type=milestone_type, tickets=tickets)
        )
    return grouped


def _feature_index(reports: list[ReleaseReport]) -> dict[str, Feature]:
    index: dict[str, Feature] = {}
    for report in reports:
        for feature in report.features:
            index[feature.key] = feature
    return index


def _tickets_for_milestone(
    report: ReleaseReport,
    milestone_type: str,
) -> list[TimelineTicket]:
    if milestone_type not in TICKET_MILESTONE_TYPES:
        return []
    tickets: list[TimelineTicket] = []
    for feature in report.features:
        tickets.append(
            TimelineTicket(
                key=feature.key,
                url=feature.url,
                color_status=feature.color_status,
                status=feature.status,
                contributor_first=(
                    feature.contributors[0].split()[0] if feature.contributors else ""
                ),
            )
        )
    return tickets



def _build_milestone_details(
    today: date,
    milestones: list[TimelineMilestone],
    ms_date: date,
    features_by_key: dict[str, Feature],
    seen_labels: set[str],
) -> list[MilestoneDetail]:
    details: list[MilestoneDetail] = []
    total_days = (ms_date - today).days
    for milestone in milestones:
        if milestone.milestone_type not in TICKET_MILESTONE_TYPES or not milestone.tickets:
            continue
        if milestone.label in seen_labels:
            continue
        seen_labels.add(milestone.label)
        features = [
            features_by_key[t.key] for t in milestone.tickets if t.key in features_by_key
        ]
        details.append(
            MilestoneDetail(
                label=milestone.label,
                milestone_date=ms_date,
                days_remaining=total_days,
                features=features,
            )
        )
    return details


def build_timeline_view(
    reports: list[ReleaseReport],
    today: date,
    timezone_label: str = "EST",
    max_date_positions: int = SLACK_MAX_DATE_POSITIONS,
) -> TimelineView:
    features_by_key = _feature_index(reports)
    grouped = _group_milestones(reports)

    if not grouped:
        return TimelineView(today=today, timezone_label=timezone_label)

    all_dates = list(grouped.keys())
    merge_today = bool(all_dates and all_dates[0] == today)

    if merge_today:
        today_milestones = grouped[today]
        future_dates = [ms_date for ms_date in all_dates if ms_date > today][:max_date_positions]
    else:
        today_milestones = []
        future_dates = all_dates[:max_date_positions]

    date_groups: list[TimelineDateGroup] = []
    previous = today
    for ms_date in future_dates:
        date_groups.append(
            TimelineDateGroup(
                date=ms_date,
                days_from_previous=(ms_date - previous).days,
                milestones=grouped[ms_date],
            )
        )
        previous = ms_date

    milestone_details: list[MilestoneDetail] = []
    seen_labels: set[str] = set()
    if merge_today:
        milestone_details.extend(
            _build_milestone_details(
                today, today_milestones, today, features_by_key, seen_labels,
            )
        )
    for group in date_groups:
        milestone_details.extend(
            _build_milestone_details(
                today, group.milestones, group.date, features_by_key, seen_labels,
            )
        )

    return TimelineView(
        today=today,
        timezone_label=timezone_label,
        merge_today=merge_today,
        today_milestones=today_milestones,
        date_groups=date_groups,
        milestone_details=milestone_details,
    )


def _month_range(start: date, end: date) -> list[tuple[int, int]]:
    months: list[tuple[int, int]] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append((year, month))
        month += 1
        if month > 12:
            month = 1
            year += 1
    return months


def build_calendar_view(
    reports: list[ReleaseReport],
    today: date,
    timezone_label: str = "EST",
) -> CalendarView:
    features_by_key = _feature_index(reports)
    grouped = _group_milestones(reports)

    upcoming = {ms_date: milestones for ms_date, milestones in grouped.items() if ms_date >= today}
    if not upcoming:
        return CalendarView(today=today, timezone_label=timezone_label)

    last_date = max(upcoming)
    months = _month_range(today.replace(day=1), last_date.replace(day=1))

    milestone_details: list[MilestoneDetail] = []
    seen_labels: set[str] = set()
    for ms_date in sorted(upcoming):
        milestone_details.extend(
            _build_milestone_details(
                today, upcoming[ms_date], ms_date, features_by_key, seen_labels,
            )
        )

    return CalendarView(
        today=today,
        timezone_label=timezone_label,
        milestones_by_date=upcoming,
        months=months,
        milestone_details=milestone_details,
    )
