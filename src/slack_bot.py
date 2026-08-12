from __future__ import annotations

from datetime import date

import httpx

from . import config
from .models import Feature, ReleaseReport
from .timeline import generate_timeline, _build_milestone_label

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


def build_message(reports: list[ReleaseReport], today: date | None = None) -> str:
    today = today or date.today()
    title = f":bar_chart: *Weekly Release Status — {today.strftime('%b %d, %Y')} ({today.strftime('%a')})*"

    timeline = generate_timeline(reports, today)

    all_ms: list[tuple[date, str, list[Feature]]] = []
    for report in reports:
        for ms in report.milestones:
            label = _build_milestone_label(ms.name, ms.milestone_type)
            all_ms.append((ms.date, label, report.features))
    all_ms.sort(key=lambda m: m[0])
    top_milestones = all_ms[:3]

    sections: list[str] = [title, timeline]
    seen_labels: set[str] = set()
    for _, label, features in top_milestones:
        if not features:
            continue
        ticket_parts = []
        for f in features:
            first_name = f.contributors[0].split()[0] if f.contributors else ""
            part = f"{_color_emoji(f.color_status)} <{f.url}|{f.key}>"
            if first_name:
                part += f" ({first_name})"
            ticket_parts.append(part)
        tickets_str = " ".join(ticket_parts)
        line = f"*{label}:* {tickets_str}"
        if line not in seen_labels:
            seen_labels.add(line)
            sections.append(line)

    return "\n".join(sections).strip()


def post_report(
    reports: list[ReleaseReport],
    today: date | None = None,
    dry_run: bool = False,
) -> None:
    today = today or date.today()
    message = build_message(reports, today)

    if dry_run:
        print(f"\n{'='*60}")
        print(f"DRY RUN — would post to #{config.SLACK_CHANNEL}")
        print(f"{'='*60}")
        print()
        print(message)
        return

    if config.SLACK_WEBHOOK_URL:
        resp = httpx.post(config.SLACK_WEBHOOK_URL, json={"text": message})
        resp.raise_for_status()
        print(f"Posted via webhook to #{config.SLACK_CHANNEL}")
    elif config.SLACK_BOT_TOKEN:
        from slack_sdk import WebClient
        client = WebClient(token=config.SLACK_BOT_TOKEN)
        client.chat_postMessage(
            channel=config.SLACK_CHANNEL,
            text=message,
        )
        print(f"Posted via bot token to #{config.SLACK_CHANNEL}")
    else:
        print("No SLACK_WEBHOOK_URL or SLACK_BOT_TOKEN set. Cannot post.")
