from __future__ import annotations

from datetime import date

import httpx

from . import config
from .models import ReleaseReport
from .teams import TeamConfig
from .timeline import generate_timeline
from .timeline_data import SLACK_MAX_DATE_POSITIONS, build_timeline_view

_COLOR_EMOJI = {
    "Green": ":large_green_circle:",
    "Yellow": ":large_yellow_circle:",
    "Red": ":red_circle:",
}


def _color_emoji(color: str | None) -> str:
    if not color:
        return ":white_circle:"
    return _COLOR_EMOJI.get(color, ":white_circle:")


def _extract_date_from_summary(text: str) -> str | None:
    import re
    m = re.search(r"as of (\d{1,2}[-‑]\w{3}[-‑]\d{4})", text)
    return m.group(1) if m else None


def _feature_line(f: Feature) -> str:
    emoji = _color_emoji(f.color_status)
    contributors = ", ".join(f.contributors) if f.contributors else ""
    line = f"{emoji} <{f.url}|{f.key}> — {f.summary}"
    if contributors:
        line += f" ({contributors})"
    if f.color_status and f.status_summary:
        as_of = _extract_date_from_summary(f.status_summary)
        if as_of:
            line += f"\n      _{f.color_status.upper()} — as of {as_of}_"
        else:
            line += f"\n      _{f.color_status.upper()}_"
    elif f.color_status:
        line += f"\n      _{f.color_status.upper()}_"
    return line


def build_message(
    reports: list[ReleaseReport],
    display_name: str,
    today: date | None = None,
) -> str:
    today = today or date.today()
    title = (
        f":bar_chart: *Weekly Release Status for {display_name} - "
        f"{today.strftime('%b %d, %Y')} ({today.strftime('%a')})*"
    )

    timeline = generate_timeline(reports, today, max_date_positions=SLACK_MAX_DATE_POSITIONS)
    view = build_timeline_view(reports, today, max_date_positions=SLACK_MAX_DATE_POSITIONS)

    sections: list[str] = [title, timeline]
    seen_lines: set[str] = set()
    for detail in view.milestone_details:
        if not detail.features:
            continue
        ticket_parts = []
        for f in detail.features:
            first_name = f.contributors[0].split()[0] if f.contributors else ""
            part = f"{_color_emoji(f.color_status)} <{f.url}|{f.key}>"
            if first_name:
                part += f" ({first_name})"
            if f.status:
                part += f" - _{f.status}_"
            ticket_parts.append(part)
        tickets_str = " ".join(ticket_parts)
        line = f"*{detail.label}* ({detail.days_remaining} days) {tickets_str}"
        if line not in seen_lines:
            seen_lines.add(line)
            sections.append(line)

    return "\n".join(sections).strip()


def post_report(
    reports: list[ReleaseReport],
    team: TeamConfig,
    today: date | None = None,
    dry_run: bool = False,
    channel_override: str | None = None,
) -> None:
    today = today or date.today()
    message = build_message(reports, team.display_name, today)
    channel = channel_override or team.slack_channel

    if dry_run:
        print(f"\n{'='*60}")
        print(f"DRY RUN — {team.display_name} → #{channel}")
        print(f"{'='*60}")
        print()
        print(message)
        return

    if team.webhook_url:
        resp = httpx.post(team.webhook_url, json={"text": message})
        resp.raise_for_status()
        print(f"Posted {team.display_name} via webhook to #{channel}")
    elif config.SLACK_BOT_TOKEN:
        from slack_sdk import WebClient
        client = WebClient(token=config.SLACK_BOT_TOKEN)
        client.chat_postMessage(
            channel=channel,
            text=message,
        )
        print(f"Posted {team.display_name} via bot token to #{channel}")
    else:
        print(f"No webhook or bot token for team {team.id!r}. Cannot post.")
