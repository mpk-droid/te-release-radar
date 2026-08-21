from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from . import config


@dataclass(frozen=True)
class TeamConfig:
    id: str
    display_name: str
    jira_team: str
    slack_channel: str
    webhook_url: str
    enabled: bool = True


def _resolve_webhook(entry: dict, team_id: str) -> str:
    if url := entry.get("webhook_url", "").strip():
        return url
    env_key = entry.get("webhook_env", "").strip()
    if env_key:
        url = os.environ.get(env_key, "").strip()
        if url:
            return url
        raise RuntimeError(
            f"Team {team_id!r}: env var {env_key!r} is not set (add webhook URL to .env)"
        )
    raise RuntimeError(
        f"Team {team_id!r}: set webhook_env or webhook_url in teams config"
    )


def _parse_team(entry: dict, *, require_webhook: bool) -> TeamConfig:
    team_id = entry.get("id", "").strip()
    if not team_id:
        raise RuntimeError("Each team entry requires an id")

    display_name = entry.get("display_name", "").strip()
    jira_team = entry.get("jira_team", "").strip()
    slack_channel = entry.get("slack_channel", "").strip()
    if not display_name or not jira_team or not slack_channel:
        raise RuntimeError(
            f"Team {team_id!r}: display_name, jira_team, and slack_channel are required"
        )

    webhook_url = ""
    if require_webhook:
        webhook_url = _resolve_webhook(entry, team_id)
    else:
        try:
            webhook_url = _resolve_webhook(entry, team_id)
        except RuntimeError:
            pass

    return TeamConfig(
        id=team_id,
        display_name=display_name,
        jira_team=jira_team,
        slack_channel=slack_channel,
        webhook_url=webhook_url,
        enabled=entry.get("enabled", True),
    )


def _load_from_file(path: Path, *, require_webhook: bool) -> list[TeamConfig]:
    data = json.loads(path.read_text())
    entries = data.get("teams", data if isinstance(data, list) else [])
    if not entries:
        raise RuntimeError(f"No teams defined in {path}")
    return [
        _parse_team(entry, require_webhook=require_webhook)
        for entry in entries
        if entry.get("enabled", True)
    ]


def _legacy_team_from_env() -> TeamConfig | None:
    jira_team = config.JIRA_TEAM.strip()
    if not jira_team:
        return None
    webhook = config.SLACK_WEBHOOK_URL.strip()
    display_name = config.TEAM_DISPLAY_NAME.strip() or jira_team.removeprefix("RHAI ").strip()
    return TeamConfig(
        id="default",
        display_name=display_name,
        jira_team=jira_team,
        slack_channel=config.SLACK_CHANNEL,
        webhook_url=webhook,
    )


def load_teams(config_path: str | None = None, *, require_webhooks: bool = True) -> list[TeamConfig]:
    """Load enabled teams from teams.json, or fall back to legacy .env vars."""
    path = Path(config_path or config.TEAMS_CONFIG)
    if path.is_file():
        return _load_from_file(path, require_webhook=require_webhooks)

    legacy = _legacy_team_from_env()
    if legacy:
        if require_webhooks and not legacy.webhook_url:
            raise RuntimeError("JIRA_TEAM is set but SLACK_WEBHOOK_URL is missing")
        return [legacy]

    raise RuntimeError(
        f"No teams configured. Create {path} from teams.json.example "
        "or set JIRA_TEAM + SLACK_WEBHOOK_URL in .env"
    )
