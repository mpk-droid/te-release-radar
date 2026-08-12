from __future__ import annotations

import re
from datetime import date

from .models import ReleaseReport


def _build_milestone_label(milestone_name: str, milestone_type: str) -> str:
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


def generate_timeline(
    reports: list[ReleaseReport], today: date | None = None, max_milestones: int = 3,
) -> str:
    today = today or date.today()

    all_ms: list[tuple[date, str, list[str]]] = []
    for report in reports:
        ticket_ids = [f.key for f in report.features]
        for ms in report.milestones:
            label = _build_milestone_label(ms.name, ms.milestone_type)
            all_ms.append((ms.date, label, ticket_ids))

    if not all_ms:
        return ""

    all_ms.sort(key=lambda m: m[0])
    milestones = all_ms[:max_milestones]

    today_label = f"{today.strftime('%b %d')} ({today.strftime('%a')})"
    ms_date_labels = [f"{d.strftime('%b %d')} ({d.strftime('%a')})" for d, *_ in milestones]
    ms_names = [label for _, label, _ in milestones]

    day_labels = []
    for i, (d, *_) in enumerate(milestones):
        prev = today if i == 0 else milestones[i - 1][0]
        gap = (d - prev).days
        day_labels.append(f"{gap} days" if gap != 1 else "1 day")

    max_content_widths = []
    for i in range(len(milestones)):
        widths = [len(ms_date_labels[i]), len(ms_names[i])]
        for t in milestones[i][2]:
            widths.append(len(f"  • {t}"))
        max_content_widths.append(max(widths))

    min_gap = 30
    pipe_positions = []
    pos = len(today_label) // 2 + 1
    pipe_positions.append(pos)
    for i in range(len(milestones)):
        content_half = max_content_widths[i] // 2 + 4
        gap = max(min_gap, content_half * 2)
        pos += gap
        pipe_positions.append(pos)

    total_width = pipe_positions[-1] + max_content_widths[-1] // 2 + 4

    lines = _build_lines(today_label, ms_date_labels, ms_names, day_labels,
                         pipe_positions, milestones, total_width)

    return "```\n" + "\n".join(lines) + "\n```"


def _build_lines(
    today_label: str,
    ms_date_labels: list[str],
    ms_names: list[str],
    day_labels: list[str],
    pipe_positions: list[int],
    milestones: list[tuple],
    total_width: int,
) -> list[str]:
    line1 = [" "] * total_width
    line2 = [" "] * total_width
    line3 = [" "] * total_width

    _center_text(line1, today_label, pipe_positions[0])
    _center_text(line3, "Today", pipe_positions[0])

    for i in range(len(milestones)):
        p = pipe_positions[i + 1]
        _center_text(line1, ms_date_labels[i], p)
        _center_text(line3, ms_names[i], p)

    for i in range(len(milestones)):
        mid = (pipe_positions[i] + pipe_positions[i + 1]) // 2
        _center_text(line1, day_labels[i], mid)

    line2[pipe_positions[0]] = "●"
    for i in range(1, len(pipe_positions) - 1):
        line2[pipe_positions[i]] = "┿"
    line2[pipe_positions[-1]] = "┥"
    for i in range(len(pipe_positions) - 1):
        start = pipe_positions[i] + 1
        end = pipe_positions[i + 1]
        for j in range(start, end):
            if line2[j] == " ":
                line2[j] = "━"

    ticket_lines: list[str] = []
    max_tickets = max((len(m[2]) for m in milestones), default=0)
    for row in range(max_tickets):
        tl = [" "] * total_width
        for i, (_, ms_name, tickets) in enumerate(milestones):
            if row < len(tickets):
                p = pipe_positions[i + 1]
                indent = p - len(ms_name) // 2 + 2
                text = f"• {tickets[row]}"
                _place_text(tl, text, indent)
        ticket_lines.append("".join(tl).rstrip())

    result = [
        "".join(line1).rstrip(),
        "".join(line2).rstrip(),
        "".join(line3).rstrip(),
    ]
    result.extend(ticket_lines)
    return result


def _center_text(line: list[str], text: str, center_pos: int) -> None:
    start = max(0, center_pos - len(text) // 2)
    _place_text(line, text, start)


def _place_text(line: list[str], text: str, start: int) -> None:
    for i, ch in enumerate(text):
        pos = start + i
        if 0 <= pos < len(line):
            line[pos] = ch
