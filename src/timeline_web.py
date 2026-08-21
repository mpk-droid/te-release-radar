from __future__ import annotations

import html
from datetime import date

from .timeline_data import TimelineView, WEB_MAX_DATE_POSITIONS, build_timeline_view
from .models import ReleaseReport

_COLOR_CLASS = {
    "Green": "status-green",
    "Yellow": "status-yellow",
    "Red": "status-red",
}


def _esc(text: str) -> str:
    return html.escape(text, quote=True)


def _status_class(color: str | None) -> str:
    return _COLOR_CLASS.get(color or "", "status-neutral")


def _format_date(d: date) -> str:
    return d.strftime("%b %d, %Y (%a)")


def _render_ticket_link(ticket) -> str:
    css = _status_class(ticket.color_status)
    meta = ticket.contributor_first or ticket.status
    meta_html = f' <span class="ticket-meta">{_esc(meta)}</span>' if meta else ""
    return (
        f'<a class="ticket-link {css}" href="{_esc(ticket.url)}" target="_blank" '
        f'rel="noopener noreferrer">{_esc(ticket.key)}</a>{meta_html}'
    )


def _render_milestone_cards(milestones) -> str:
    parts: list[str] = []
    for milestone in milestones:
        parts.append(
            f'<div class="milestone-card">'
            f'<div class="milestone-label">{_esc(milestone.label)}</div>'
        )
        if milestone.tickets:
            parts.append('<ul class="ticket-list">')
            for ticket in milestone.tickets:
                parts.append(f"<li>{_render_ticket_link(ticket)}</li>")
            parts.append("</ul>")
        parts.append("</div>")
    return "".join(parts)


def _render_timeline(view: TimelineView) -> str:
    if not view.date_groups and not view.today_milestones:
        return '<p class="empty">No upcoming milestones.</p>'

    today_label = _format_date(view.today)
    parts = ['<div class="timeline">', '<div class="timeline-track">']

    parts.append(
        f'<div class="timeline-node today-node">'
        f'<div class="node-dot today-dot"></div>'
        f'<div class="node-date">{_esc(today_label)}</div>'
        f'<div class="node-caption">Today</div>'
    )
    if view.merge_today and view.today_milestones:
        parts.append(f'<div class="node-milestones">{_render_milestone_cards(view.today_milestones)}</div>')
    parts.append("</div>")

    for group in view.date_groups:
        parts.append(
            f'<div class="timeline-gap"><span>{group.days_from_previous}d</span></div>'
        )
        parts.append(
            f'<div class="timeline-node">'
            f'<div class="node-dot"></div>'
            f'<div class="node-date">{_esc(_format_date(group.date))}</div>'
            f'<div class="node-milestones">{_render_milestone_cards(group.milestones)}</div>'
            f'</div>'
        )

    parts.append("</div></div>")
    return "".join(parts)


def _render_details(view: TimelineView) -> str:
    if not view.milestone_details:
        return ""

    parts = ['<section class="details">', "<h2>Milestone details</h2>"]
    for detail in view.milestone_details:
        parts.append(
            f'<div class="detail-row">'
            f'<h3>{_esc(detail.label)} '
            f'<span class="days">({detail.days_remaining} days)</span></h3>'
        )
        parts.append('<ul class="feature-list">')
        for feature in detail.features:
            css = _status_class(feature.color_status)
            contributor = feature.contributors[0].split()[0] if feature.contributors else ""
            suffix = f" ({_esc(contributor)})" if contributor else ""
            status = f' — <em>{_esc(feature.status)}</em>' if feature.status else ""
            parts.append(
                f'<li><span class="status-dot {css}"></span>'
                f'<a href="{_esc(feature.url)}" target="_blank" rel="noopener noreferrer">'
                f'{_esc(feature.key)}</a>{suffix}{status}'
                f'<div class="feature-summary">{_esc(feature.summary)}</div>'
                f'</li>'
            )
        parts.append("</ul></div>")
    parts.append("</section>")
    return "".join(parts)


def render_page(
    *,
    team_id: str,
    team_name: str,
    team_query: str,
    teams: list[tuple[str, str]],
    reports: list[ReleaseReport],
    today: date,
    timezone_label: str,
    generated_at: str,
    error: str | None = None,
) -> str:
    view = build_timeline_view(
        reports, today, timezone_label=timezone_label, max_date_positions=WEB_MAX_DATE_POSITIONS,
    )
    team_options = "".join(
        f'<option value="{_esc(tid)}"{" selected" if tid == team_id else ""}>'
        f'{_esc(name)}</option>'
        for tid, name in teams
    )

    body = ""
    if error:
        body = f'<div class="error">{_esc(error)}</div>'
    else:
        body = _render_timeline(view) + _render_details(view)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Release Radar — {_esc(team_name)}</title>
  <style>
    :root {{
      --bg: #f4f6f8;
      --card: #ffffff;
      --text: #151515;
      --muted: #5c6870;
      --line: #c7d0d8;
      --accent: #0066cc;
      --green: #2e7d32;
      --yellow: #ed6c02;
      --red: #d32f2f;
      --neutral: #90a4ae;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Red Hat Text", "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    .page {{
      max-width: 1200px;
      margin: 0 auto;
      padding: 24px 20px 48px;
    }}
    header {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 20px 24px;
      margin-bottom: 24px;
    }}
    h1 {{
      margin: 0 0 8px;
      font-size: 1.5rem;
    }}
    .meta {{
      color: var(--muted);
      font-size: 0.95rem;
    }}
    .team-form {{
      margin-top: 16px;
      display: flex;
      gap: 12px;
      align-items: center;
      flex-wrap: wrap;
    }}
    .share-link {{
      margin-top: 12px;
      font-size: 0.92rem;
      color: var(--muted);
    }}
    .share-link code {{
      background: #eef2f5;
      padding: 2px 6px;
      border-radius: 6px;
      color: var(--text);
    }}
    .share-link a {{
      color: var(--accent);
      text-decoration: none;
    }}
    .share-link a:hover {{ text-decoration: underline; }}
    label {{ font-weight: 600; }}
    select {{
      min-width: 240px;
      padding: 8px 12px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      font: inherit;
    }}
    .timeline {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 24px;
      overflow-x: auto;
    }}
    .timeline-track {{
      display: flex;
      align-items: flex-start;
      min-width: max-content;
      gap: 0;
    }}
    .timeline-node {{
      min-width: 220px;
      max-width: 280px;
      text-align: center;
      position: relative;
    }}
    .timeline-gap {{
      align-self: flex-start;
      padding-top: 6px;
      min-width: 72px;
      text-align: center;
      color: var(--muted);
      font-size: 0.85rem;
      position: relative;
    }}
    .timeline-gap::before {{
      content: "";
      position: absolute;
      top: 14px;
      left: 0;
      right: 0;
      height: 2px;
      background: var(--line);
      z-index: 0;
    }}
    .timeline-gap span {{
      position: relative;
      background: var(--card);
      padding: 0 8px;
      z-index: 1;
    }}
    .node-dot {{
      width: 14px;
      height: 14px;
      border-radius: 50%;
      background: var(--accent);
      margin: 0 auto 10px;
      border: 3px solid #dbeafe;
    }}
    .today-dot {{
      background: #111;
      border-color: #ddd;
    }}
    .node-date {{
      font-weight: 600;
      font-size: 0.95rem;
    }}
    .node-caption, .days {{
      color: var(--muted);
      font-size: 0.85rem;
    }}
    .node-milestones {{
      margin-top: 14px;
      text-align: left;
    }}
    .milestone-card {{
      border: 1px solid var(--line);
      border-radius: 10px;
      padding: 12px;
      margin-bottom: 10px;
      background: #fafbfc;
    }}
    .milestone-label {{
      font-weight: 600;
      margin-bottom: 8px;
      font-size: 0.92rem;
    }}
    .ticket-list {{
      list-style: none;
      margin: 0;
      padding: 0;
    }}
    .ticket-list li {{
      margin: 6px 0;
    }}
    .ticket-link {{
      text-decoration: none;
      font-weight: 600;
      color: var(--accent);
    }}
    .ticket-link:hover {{ text-decoration: underline; }}
    .ticket-meta {{
      color: var(--muted);
      font-size: 0.85rem;
      font-weight: 400;
    }}
    .status-green {{ color: var(--green); }}
    .status-yellow {{ color: var(--yellow); }}
    .status-red {{ color: var(--red); }}
    .status-neutral {{ color: var(--neutral); }}
    .details {{
      margin-top: 24px;
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 24px;
    }}
    .details h2 {{
      margin-top: 0;
    }}
    .detail-row + .detail-row {{
      margin-top: 20px;
      padding-top: 20px;
      border-top: 1px solid var(--line);
    }}
    .detail-row h3 {{
      margin: 0 0 10px;
      font-size: 1.05rem;
    }}
    .feature-list {{
      list-style: none;
      margin: 0;
      padding: 0;
    }}
    .feature-list li {{
      margin: 10px 0;
    }}
    .feature-list a {{
      color: var(--accent);
      font-weight: 600;
      text-decoration: none;
    }}
    .feature-summary {{
      color: var(--muted);
      font-size: 0.92rem;
      margin-top: 2px;
    }}
    .status-dot {{
      display: inline-block;
      width: 10px;
      height: 10px;
      border-radius: 50%;
      margin-right: 8px;
      background: var(--neutral);
    }}
    .status-dot.status-green {{ background: var(--green); }}
    .status-dot.status-yellow {{ background: var(--yellow); }}
    .status-dot.status-red {{ background: var(--red); }}
    .error {{
      background: #fdecea;
      border: 1px solid #f5c2c0;
      color: #611a15;
      padding: 16px;
      border-radius: 10px;
    }}
    .empty {{
      color: var(--muted);
      margin: 0;
    }}
  </style>
</head>
<body>
  <div class="page">
    <header>
      <h1>Release Radar — {_esc(team_name)}</h1>
      <div class="meta">
        Timeline anchored to <strong>{_esc(_format_date(today))}</strong>
        ({_esc(timezone_label)}) · loaded {_esc(generated_at)}
      </div>
      <form class="team-form" method="get" action="/">
        <label for="team">Team</label>
        <select id="team" name="team" onchange="this.form.submit()">
          {team_options}
        </select>
      </form>
      <div class="share-link">
        Bookmark this team:
        <a id="team-link" href="/?team={_esc(team_query)}"><code>/?team={_esc(team_query)}</code></a>
      </div>
    </header>
    {body}
  </div>
</body>
</html>"""
