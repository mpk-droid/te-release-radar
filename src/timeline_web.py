from __future__ import annotations

import calendar
import html
from datetime import date

from .timeline_data import CalendarView, MilestoneDetail, build_calendar_view
from .models import ReleaseReport

_COLOR_CLASS = {
    "Green": "status-green",
    "Yellow": "status-yellow",
    "Red": "status-red",
}

_WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
_MONTHS_AHEAD = 3


def _esc(text: str) -> str:
    return html.escape(text, quote=True)


def _status_class(color: str | None) -> str:
    return _COLOR_CLASS.get(color or "", "status-neutral")


def _format_date(d: date) -> str:
    return d.strftime("%b %d, %Y (%a)")


def _month_key(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def _parse_month(value: str | None, today: date) -> tuple[int, int]:
    if value:
        try:
            year_s, month_s = value.split("-", 1)
            year, month = int(year_s), int(month_s)
            if 1 <= month <= 12:
                return year, month
        except ValueError:
            pass
    return today.year, today.month


def _month_choices(today: date) -> list[tuple[str, str]]:
    choices: list[tuple[str, str]] = []
    year, month = today.year, today.month
    for _ in range(_MONTHS_AHEAD):
        key = _month_key(year, month)
        label = f"{calendar.month_name[month]} {year}"
        choices.append((key, label))
        month += 1
        if month > 12:
            month = 1
            year += 1
    return choices


def _render_ticket_link(ticket) -> str:
    css = _status_class(ticket.color_status)
    meta = ticket.contributor_first or ticket.status
    meta_html = f' <span class="ticket-meta">{_esc(meta)}</span>' if meta else ""
    return (
        f'<a class="ticket-link {css}" href="{_esc(ticket.url)}" target="_blank" '
        f'rel="noopener noreferrer">{_esc(ticket.key)}</a>{meta_html}'
    )


def _render_cell_milestones(milestones) -> str:
    parts: list[str] = []
    for milestone in milestones:
        parts.append(f'<div class="cell-milestone">{_esc(milestone.label)}</div>')
        if milestone.tickets:
            parts.append('<ul class="cell-tickets">')
            for ticket in milestone.tickets:
                parts.append(f"<li>{_render_ticket_link(ticket)}</li>")
            parts.append("</ul>")
    return "".join(parts)


def _render_month_grid(view: CalendarView, year: int, month: int) -> str:
    cal = calendar.Calendar(firstweekday=calendar.SUNDAY)
    parts = ['<div class="cal-grid">']
    parts.append('<div class="cal-week cal-header">')
    for weekday in _WEEKDAYS:
        parts.append(f'<div class="cal-weekday">{weekday}</div>')
    parts.append("</div>")

    for week in cal.monthdayscalendar(year, month):
        parts.append('<div class="cal-week">')
        for day in week:
            if day == 0:
                parts.append('<div class="cal-day empty"></div>')
                continue
            cell_date = date(year, month, day)
            milestones = view.milestones_by_date.get(cell_date, [])
            classes = ["cal-day"]
            if cell_date == view.today:
                classes.append("today")
            if cell_date < view.today:
                classes.append("past")
            if milestones:
                classes.append("has-milestones")
            else:
                classes.append("unused")

            body = _render_cell_milestones(milestones) if milestones else ""
            parts.append(
                f'<div class="{" ".join(classes)}">'
                f'<div class="cal-day-num">{day}</div>'
                f'{body}'
                f'</div>'
            )
        parts.append("</div>")

    parts.append("</div>")
    return "".join(parts)


def _render_calendar_panel(
    view: CalendarView,
    *,
    year: int,
    month: int,
    team_query: str,
    month_query: str,
    month_choices: list[tuple[str, str]],
) -> str:
    if not view.milestones_by_date:
        return '<p class="empty">No upcoming milestones.</p>'

    month_options = "".join(
        f'<option value="{_esc(key)}"{" selected" if key == month_query else ""}>'
        f'{_esc(label)}</option>'
        for key, label in month_choices
    )

    return (
        f'<section class="calendar-panel">'
        f'<form class="month-form" method="get" action="/">'
        f'<input type="hidden" name="team" value="{_esc(team_query)}">'
        f'<label for="month">Month</label>'
        f'<select id="month" name="month" onchange="this.form.submit()">{month_options}</select>'
        f'</form>'
        f'<div class="cal-month">'
        f'<h2>{_esc(calendar.month_name[month])} {year}</h2>'
        f'{_render_month_grid(view, year, month)}'
        f'</div>'
        f'</section>'
    )


def _details_for_month(details: list[MilestoneDetail], year: int, month: int) -> list[MilestoneDetail]:
    return [
        detail for detail in details
        if detail.milestone_date.year == year and detail.milestone_date.month == month
    ]


def _render_detail_row(detail: MilestoneDetail) -> str:
    parts = [
        f'<div class="detail-row">'
        f'<h4>{_esc(detail.label)} '
        f'<span class="days">({detail.days_remaining} days)</span></h4>'
    ]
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
    return "".join(parts)


def _render_details_panel(
    details: list[MilestoneDetail],
    month_choices: list[tuple[str, str]],
) -> str:
    parts = ['<aside class="details-panel">', "<h2>Milestone details</h2>"]
    has_any = False

    for key, label in month_choices:
        year_s, month_s = key.split("-", 1)
        year, month = int(year_s), int(month_s)
        month_details = _details_for_month(details, year, month)
        if not month_details:
            continue

        has_any = True
        parts.append(f'<section class="detail-month-group">')
        parts.append(f'<h3 class="detail-month-heading">{_esc(label)}</h3>')
        for detail in month_details:
            parts.append(_render_detail_row(detail))
        parts.append("</section>")

    if not has_any:
        parts.append('<p class="empty-month">No upcoming ticket milestones.</p>')

    parts.append("</aside>")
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
    selected_month: str | None = None,
    error: str | None = None,
) -> str:
    view = build_calendar_view(reports, today, timezone_label=timezone_label)
    year, month = _parse_month(selected_month, today)
    month_query = _month_key(year, month)
    month_choices = _month_choices(today)

    team_options = "".join(
        f'<option value="{_esc(tid)}"{" selected" if tid == team_id else ""}>'
        f'{_esc(name)}</option>'
        for tid, name in teams
    )

    body = ""
    if error:
        body = f'<div class="error">{_esc(error)}</div>'
    else:
        body = (
            '<div class="main-layout">'
            + _render_calendar_panel(
                view,
                year=year,
                month=month,
                team_query=team_query,
                month_query=month_query,
                month_choices=month_choices,
            )
            + _render_details_panel(view.milestone_details, month_choices)
            + "</div>"
        )

    bookmark = f"/?team={_esc(team_query)}&month={_esc(month_query)}"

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
      --today-bg: #eef4ff;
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
      max-width: 1920px;
      margin: 0 auto;
      padding: 24px 24px 48px;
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
    .header-controls {{
      margin-top: 16px;
      display: flex;
      gap: 20px;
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
      min-width: 200px;
      padding: 8px 12px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      font: inherit;
    }}
    .main-layout {{
      display: flex;
      gap: 24px;
      align-items: flex-start;
    }}
    .calendar-panel {{
      flex: 1 1 0;
      min-width: 0;
      display: flex;
      flex-direction: column;
      overflow-x: auto;
    }}
    .month-form {{
      width: 100%;
      display: flex;
      gap: 12px;
      align-items: center;
      margin-bottom: 16px;
    }}
    .cal-month {{
      width: 100%;
      min-width: 1120px;
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 24px;
    }}
    .cal-month h2 {{
      margin: 0 0 16px;
      font-size: 1.2rem;
      text-align: center;
    }}
    .cal-grid {{
      display: flex;
      flex-direction: column;
      gap: 1px;
      background: var(--line);
      border: 1px solid var(--line);
      border-radius: 8px;
      overflow: hidden;
    }}
    .cal-week {{
      display: flex;
      gap: 2px;
      align-items: stretch;
    }}
    .cal-week.cal-header {{
      background: var(--line);
    }}
    .cal-weekday {{
      flex: 1 1 0;
      min-width: 160px;
      background: #eef2f5;
      padding: 10px 8px;
      font-size: 0.8rem;
      font-weight: 700;
      text-transform: uppercase;
      color: var(--muted);
      text-align: center;
    }}
    .cal-day {{
      flex: 1 1 0;
      min-width: 160px;
      height: 160px;
      padding: 10px;
      background: #e9ecef;
      color: #8a949e;
      overflow: auto;
      overflow-wrap: anywhere;
      word-break: break-word;
    }}
    .cal-day-num {{
      font-weight: 500;
      font-size: 0.9rem;
      margin-bottom: 4px;
      color: #8a949e;
    }}
    .cal-day.today {{
      box-shadow: inset 0 0 0 2px var(--accent);
    }}
    .cal-day.has-milestones {{
      background: #fbfcfe;
      color: var(--text);
    }}
    .cal-day.has-milestones .cal-day-num {{
      color: var(--text);
      font-weight: 700;
    }}
    .cal-day.today.has-milestones {{
      background: var(--today-bg);
    }}
    .cell-milestone {{
      font-size: 0.85rem;
      font-weight: 600;
      line-height: 1.3;
      margin-top: 6px;
    }}
    .cell-tickets {{
      list-style: none;
      margin: 4px 0 0;
      padding: 0;
    }}
    .cell-tickets li {{
      margin: 3px 0;
      font-size: 0.82rem;
      line-height: 1.35;
      overflow-wrap: anywhere;
    }}
    .details-panel {{
      width: 360px;
      flex-shrink: 0;
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 20px;
      position: sticky;
      top: 24px;
      max-height: calc(100vh - 48px);
      overflow-y: auto;
    }}
    .details-panel h2 {{
      margin: 0 0 16px;
      font-size: 1.1rem;
    }}
    .detail-month-group + .detail-month-group {{
      margin-top: 24px;
      padding-top: 24px;
      border-top: 1px solid var(--line);
    }}
    .detail-month-heading {{
      margin: 0 0 12px;
      font-size: 1rem;
      color: var(--muted);
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }}
    .detail-row + .detail-row {{
      margin-top: 18px;
      padding-top: 18px;
      border-top: 1px solid var(--line);
    }}
    .detail-row h4 {{
      margin: 0 0 8px;
      font-size: 0.98rem;
    }}
    .days {{ color: var(--muted); font-size: 0.85rem; }}
    .feature-list {{ list-style: none; margin: 0; padding: 0; }}
    .feature-list li {{ margin: 10px 0; }}
    .feature-list a {{
      color: var(--accent);
      font-weight: 600;
      text-decoration: none;
    }}
    .feature-summary {{
      color: var(--muted);
      font-size: 0.88rem;
      margin-top: 2px;
    }}
    .ticket-link {{
      text-decoration: none;
      font-weight: 600;
      color: var(--accent);
    }}
    .ticket-link:hover {{ text-decoration: underline; }}
    .ticket-meta {{ color: var(--muted); font-weight: 400; }}
    .status-green {{ color: var(--green); }}
    .status-yellow {{ color: var(--yellow); }}
    .status-red {{ color: var(--red); }}
    .status-neutral {{ color: var(--neutral); }}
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
    .empty, .empty-month {{
      color: var(--muted);
      margin: 0;
      font-size: 0.92rem;
    }}
    @media (max-width: 1100px) {{
      .main-layout {{ flex-direction: column; }}
      .details-panel {{
        width: 100%;
        position: static;
        max-height: none;
      }}
    }}
  </style>
</head>
<body>
  <div class="page">
    <header>
      <h1>Release Radar — {_esc(team_name)}</h1>
      <div class="meta">
        Calendar anchored to <strong>{_esc(_format_date(today))}</strong>
        ({_esc(timezone_label)}) · loaded {_esc(generated_at)}
      </div>
      <form class="header-controls" method="get" action="/">
        <label for="team">Team</label>
        <select id="team" name="team" onchange="this.form.submit()">
          {team_options}
        </select>
        <input type="hidden" name="month" value="{_esc(month_query)}">
      </form>
      <div class="share-link">
        Bookmark this view:
        <a href="{bookmark}"><code>{bookmark}</code></a>
      </div>
    </header>
    {body}
  </div>
</body>
</html>"""
