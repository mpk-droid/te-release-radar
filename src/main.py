from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from . import config
from . import slack_bot
from .report_builder import build_reports, load_release_entries
from .teams import load_teams


def run(
    dry_run: bool = False,
    milestones_file: str | None = None,
    team_id: str | None = None,
    teams_config: str | None = None,
    channel_override: str | None = None,
) -> None:
    today = date.today()

    if milestones_file:
        import os
        print(f"Loading milestones from {milestones_file}...")
        release_entries = load_release_entries(today, milestones_file=milestones_file)
        if ".run" not in Path(milestones_file).parts:
            os.remove(milestones_file)
            print(f"Deleted {milestones_file} to prevent stale reuse.")
    else:
        try:
            release_entries = load_release_entries(today)
        except RuntimeError as exc:
            print(f"ERROR: {exc}")
            sys.exit(1)

    teams = load_teams(teams_config)
    if team_id:
        teams = [t for t in teams if t.id == team_id]
    if not teams:
        print(f"No enabled team matching {team_id!r}.")
        sys.exit(1)

    for team in teams:
        print(f"\n{'=' * 60}")
        print(f"Team: {team.display_name} (#{team.slack_channel})")
        print(f"{'=' * 60}")
        reports = build_reports(release_entries, team.jira_team)
        for report in reports:
            fv = report.release.fix_version_name
            print(f"\n  {fv}: {report.completion_total} features")
            for m in report.milestones:
                print(f"  Milestone: {m.milestone_type} — {m.date} ({m.days_remaining}d)")
        override = channel_override if len(teams) == 1 else None
        slack_bot.post_report(
            reports,
            team=team,
            today=today,
            dry_run=dry_run,
            channel_override=override,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="TE Release Radar — weekly status bot")
    parser.add_argument("--dry-run", action="store_true", help="Print message without posting to Slack")
    parser.add_argument("--channel", help="Override Slack channel (single team only)")
    parser.add_argument("--team", help="Run for one team id from teams.json")
    parser.add_argument("--teams-config", help="Path to teams JSON (default: teams.json)")
    parser.add_argument("--milestones-file", help="JSON file with milestone data (from MCP or other source)")
    args = parser.parse_args()

    try:
        from dotenv import load_dotenv
        load_dotenv()
        from . import config as cfg
        cfg.PP_API_TOKEN = cfg._env("PP_API_TOKEN")
        cfg.JIRA_API_TOKEN = cfg._env("JIRA_API_TOKEN")
        cfg.JIRA_USER_EMAIL = cfg._env("JIRA_USER_EMAIL")
        cfg.SLACK_BOT_TOKEN = cfg._env("SLACK_BOT_TOKEN")
        cfg.SLACK_WEBHOOK_URL = cfg._env("SLACK_WEBHOOK_URL")
        cfg.SLACK_CHANNEL = cfg._env("SLACK_CHANNEL", "team-tooling-experience")
        cfg.TEAMS_CONFIG = cfg._env("TEAMS_CONFIG", "teams.json")
        cfg.TEAM_DISPLAY_NAME = cfg._env("TEAM_DISPLAY_NAME")
        cfg.JIRA_TEAM = cfg._env("JIRA_TEAM", "RHAI Tooling Experience")
        cfg.MILESTONES_FILE = cfg._env("MILESTONES_FILE", ".run/milestones.built.json")
        cfg.DRY_RUN = cfg._env("DRY_RUN", "false").lower() in ("true", "1", "yes")
    except ImportError:
        pass

    dry_run = args.dry_run or config.DRY_RUN
    run(
        dry_run=dry_run,
        milestones_file=args.milestones_file,
        team_id=args.team,
        teams_config=args.teams_config,
        channel_override=args.channel,
    )


if __name__ == "__main__":
    main()
