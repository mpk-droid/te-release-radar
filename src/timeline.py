from __future__ import annotations

from datetime import date

from .models import ReleaseReport
from .timeline_data import build_milestone_label, build_timeline_view


def _build_milestone_label(milestone_name: str, milestone_type: str) -> str:
    """Backward-compatible alias."""
    return build_milestone_label(milestone_name, milestone_type)


def generate_timeline(
    reports: list[ReleaseReport], today: date | None = None, max_date_positions: int = 3,
) -> str:
    today = today or date.today()
    view = build_timeline_view(reports, today, max_date_positions=max_date_positions)
    if not view.date_groups and not view.today_milestones:
        return ""

    today_label = f"{today.strftime('%b %d')} ({today.strftime('%a')})"
    date_labels = [
        f"{group.date.strftime('%b %d')} ({group.date.strftime('%a')})"
        for group in view.date_groups
    ]
    day_labels = [f"{group.days_from_previous}d" for group in view.date_groups]

    below_columns: list[list[tuple[str, list[str]]]] = []
    if view.merge_today:
        below_columns.append([
            (m.label, [t.key for t in m.tickets]) for m in view.today_milestones
        ])
    for group in view.date_groups:
        below_columns.append([
            (m.label, [t.key for t in m.tickets]) for m in group.milestones
        ])

    min_gap = 30
    pipe_positions = []
    pos = len(today_label) // 2 + 1
    pipe_positions.append(pos)

    date_group_start = 1 if view.merge_today else 0
    for i, group in enumerate(view.date_groups):
        label = date_labels[i]
        entries = below_columns[date_group_start + i]
        widths = [len(label)]
        for milestone_label, tickets in entries:
            widths.append(len(milestone_label))
            for ticket in tickets:
                widths.append(len(f"    - {ticket}"))
        content_half = max(widths) // 2 + 4
        pos += max(min_gap, content_half * 2)
        pipe_positions.append(pos)

    total_width = pipe_positions[-1] + max(len(today_label), 20) // 2 + 4
    lines = _build_lines(
        today_label=today_label,
        date_labels=date_labels,
        day_labels=day_labels,
        pipe_positions=pipe_positions,
        below_columns=below_columns,
        merge_today=view.merge_today,
        total_width=total_width,
    )
    return "```\n" + "\n".join(lines) + "\n```"


def _build_lines(
    *,
    today_label: str,
    date_labels: list[str],
    day_labels: list[str],
    pipe_positions: list[int],
    below_columns: list[list[tuple[str, list[str]]]],
    merge_today: bool,
    total_width: int,
) -> list[str]:
    line1 = [" "] * total_width
    line2 = [" "] * total_width

    _center_text(line1, today_label, pipe_positions[0])
    for i, date_label in enumerate(date_labels):
        _center_text(line1, date_label, pipe_positions[i + 1])

    date_ranges = []
    all_header_labels = [today_label] + date_labels
    for i, label in enumerate(all_header_labels):
        p = pipe_positions[i]
        half = len(label) // 2
        date_ranges.append((p - half, p + half + len(label) % 2))

    for i, gap_label in enumerate(day_labels):
        start = pipe_positions[i]
        end = pipe_positions[i + 1]
        mid = (start + end) // 2
        _center_text(line1, gap_label, mid)
        label_half = len(gap_label) // 2
        label_start = mid - label_half
        label_end = label_start + len(gap_label)
        left_bound = date_ranges[i][1] + 2
        right_bound = date_ranges[i + 1][0] - 3
        for j in range(left_bound, right_bound + 1):
            if label_start - 2 <= j <= label_end + 1:
                continue
            if j < len(line1) and line1[j] == " ":
                line1[j] = "-"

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

    below_lines: list[list[str]] = []
    while len(below_lines) <= 0:
        below_lines.append([" "] * total_width)
    _center_text(below_lines[0], "Today", pipe_positions[0])

    if merge_today:
        if below_columns:
            _append_column_entries(
                below_lines, below_columns[0], pipe_positions[0], start_row=1, total_width=total_width,
            )
        for col_idx in range(1, len(below_columns)):
            if col_idx >= len(pipe_positions):
                break
            _append_column_entries(
                below_lines,
                below_columns[col_idx],
                pipe_positions[col_idx],
                start_row=0,
                total_width=total_width,
            )
    else:
        for col_idx, entries in enumerate(below_columns):
            pipe_idx = col_idx + 1
            if pipe_idx >= len(pipe_positions):
                break
            _append_column_entries(
                below_lines, entries, pipe_positions[pipe_idx], start_row=0, total_width=total_width,
            )

    result = [
        "".join(line1).rstrip(),
        "".join(line2).rstrip(),
    ]
    for bl in below_lines:
        result.append("".join(bl).rstrip())
    return result


def _append_column_entries(
    below_lines: list[list[str]],
    entries: list[tuple[str, list[str]]],
    pipe_pos: int,
    *,
    start_row: int,
    total_width: int,
) -> None:
    if not entries:
        return
    row = start_row
    for label, tickets in entries:
        while row >= len(below_lines):
            below_lines.append([" "] * total_width)
        _place_text(below_lines[row], label, max(0, pipe_pos - len(label) // 2))
        row += 1
        for ticket in tickets:
            while row >= len(below_lines):
                below_lines.append([" "] * total_width)
            ticket_text = f"  - {ticket}"
            _place_text(below_lines[row], ticket_text, max(0, pipe_pos - len(ticket_text) // 2))
            row += 1


def _center_text(line: list[str], text: str, center_pos: int) -> None:
    start = max(0, center_pos - len(text) // 2)
    _place_text(line, text, start)


def _place_text(line: list[str], text: str, start: int) -> None:
    for i, ch in enumerate(text):
        pos = start + i
        if 0 <= pos < len(line):
            line[pos] = ch
