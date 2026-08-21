from __future__ import annotations

import argparse
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from . import config
from .report_builder import build_reports, load_release_entries
from .teams import TeamConfig, load_teams
from .time_utils import EST, now_est_label, today_est
from .timeline_data import build_calendar_view
from .timeline_web import render_page, _month_key

app = FastAPI(title="Release Radar", version="0.1.0")


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv()
        from . import config as cfg
        cfg.PP_API_TOKEN = cfg._env("PP_API_TOKEN")
        cfg.JIRA_API_TOKEN = cfg._env("JIRA_API_TOKEN")
        cfg.JIRA_USER_EMAIL = cfg._env("JIRA_USER_EMAIL")
        cfg.TEAMS_CONFIG = cfg._env("TEAMS_CONFIG", "teams.json")
        cfg.MILESTONES_FILE = cfg._env("MILESTONES_FILE", ".run/milestones.built.json")
        cfg.WEB_HOST = cfg._env("WEB_HOST", "127.0.0.1")
        cfg.WEB_PORT = int(cfg._env("WEB_PORT", "8080"))
    except ImportError:
        pass


def _team_slug(value: str) -> str:
    return value.strip().lower().replace("_", "-").replace(" ", "-")


def _team_choices():
    teams = load_teams(require_webhooks=False)
    return [(team.id, team.display_name) for team in teams]


def _resolve_team(team_param: str | None) -> TeamConfig:
    teams = load_teams(require_webhooks=False)
    if not teams:
        raise HTTPException(status_code=500, detail="No teams configured")
    if not team_param:
        return teams[0]

    param = team_param.strip()
    param_slug = _team_slug(param)
    for team in teams:
        if team.id == param or _team_slug(team.id) == param_slug:
            return team
        if team.display_name.lower() == param.lower():
            return team
        if _team_slug(team.display_name) == param_slug:
            return team

    raise HTTPException(status_code=404, detail=f"Unknown team: {team_param}")


def _build_team_report(team_param: str | None):
    today = today_est()
    tz_label = datetime.now(EST).strftime("%Z")
    team = _resolve_team(team_param)
    release_entries = load_release_entries(today)
    reports = build_reports(release_entries, team.jira_team)
    view = build_calendar_view(reports, today, timezone_label=tz_label)
    return team, reports, view, today, tz_label


@app.get("/", response_class=HTMLResponse)
def index(
    team: str | None = Query(default=None),
    month: str | None = Query(default=None),
) -> HTMLResponse:
    if team is None:
        default = _resolve_team(None)
        today = today_est()
        month_param = f"&month={month}" if month else f"&month={_month_key(today.year, today.month)}"
        return RedirectResponse(url=f"/?team={default.id}{month_param}", status_code=302)

    teams = _team_choices()
    try:
        selected = _resolve_team(team)
        if team != selected.id:
            month_q = f"&month={month}" if month else ""
            return RedirectResponse(url=f"/?team={selected.id}{month_q}", status_code=302)

        release_entries = load_release_entries(today_est())
        reports = build_reports(release_entries, selected.jira_team)
        html = render_page(
            team_id=selected.id,
            team_name=selected.display_name,
            team_query=selected.id,
            teams=teams,
            reports=reports,
            today=today_est(),
            timezone_label=datetime.now(EST).strftime("%Z"),
            generated_at=now_est_label(),
            selected_month=month,
        )
        return HTMLResponse(html)
    except HTTPException:
        raise
    except Exception as exc:
        fallback_team = teams[0] if teams else ("", "")
        html = render_page(
            team_id=fallback_team[0],
            team_name=fallback_team[1] or "Release Radar",
            team_query=fallback_team[0],
            teams=teams,
            reports=[],
            today=today_est(),
            timezone_label=datetime.now(EST).strftime("%Z"),
            generated_at=now_est_label(),
            selected_month=month,
            error=str(exc),
        )
        return HTMLResponse(html, status_code=500)


@app.get("/api/teams")
def api_teams():
    teams = load_teams(require_webhooks=False)
    return [
        {
            "id": team.id,
            "display_name": team.display_name,
            "jira_team": team.jira_team,
            "slack_channel": team.slack_channel,
        }
        for team in teams
    ]


@app.get("/api/report")
def api_report(team: str | None = Query(default=None)):
    try:
        selected, reports, view, today, tz_label = _build_team_report(team)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return JSONResponse({
        "team": {
            "id": selected.id,
            "display_name": selected.display_name,
            "jira_team": selected.jira_team,
            "slack_channel": selected.slack_channel,
        },
        "today": today.isoformat(),
        "timezone": tz_label,
        "generated_at": now_est_label(),
        "calendar": {
            "months": [{"year": y, "month": m} for y, m in view.months],
            "milestones_by_date": {
                ms_date.isoformat(): [
                    {
                        "label": milestone.label,
                        "milestone_type": milestone.milestone_type,
                        "tickets": [
                            {
                                "key": ticket.key,
                                "url": ticket.url,
                                "color_status": ticket.color_status,
                                "status": ticket.status,
                                "contributor_first": ticket.contributor_first,
                            }
                            for ticket in milestone.tickets
                        ],
                    }
                    for milestone in milestones
                ]
                for ms_date, milestones in sorted(view.milestones_by_date.items())
            },
        },
        "milestone_details": [
            {
                "label": detail.label,
                "milestone_date": detail.milestone_date.isoformat(),
                "days_remaining": detail.days_remaining,
                "features": [
                    {
                        "key": feature.key,
                        "summary": feature.summary,
                        "url": feature.url,
                        "color_status": feature.color_status,
                        "status": feature.status,
                        "contributors": feature.contributors,
                    }
                    for feature in detail.features
                ],
            }
            for detail in view.milestone_details
        ],
        "reports": [
            {
                "release": report.release.fix_version_name,
                "feature_count": len(report.features),
            }
            for report in reports
        ],
    })


def main() -> None:
    _load_dotenv()
    parser = argparse.ArgumentParser(description="Release Radar web UI")
    parser.add_argument("--host", default=config.WEB_HOST)
    parser.add_argument("--port", type=int, default=config.WEB_PORT)
    parser.add_argument("--reload", action="store_true", help="Auto-reload on code changes")
    args = parser.parse_args()

    import uvicorn
    uvicorn.run("src.web_app:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
