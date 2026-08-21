from __future__ import annotations

import os


def _env(key: str, default: str | None = None, required: bool = False) -> str:
    val = os.environ.get(key, default)
    if required and not val:
        raise RuntimeError(f"Missing required env var: {key}")
    return val or ""


PP_BASE_URL = _env("PP_BASE_URL", "https://pp.engineering.redhat.com")
PP_API_TOKEN = _env("PP_API_TOKEN")

JIRA_BASE_URL = _env("JIRA_BASE_URL", "https://redhat.atlassian.net")
JIRA_API_TOKEN = _env("JIRA_API_TOKEN")
JIRA_USER_EMAIL = _env("JIRA_USER_EMAIL")

SLACK_BOT_TOKEN = _env("SLACK_BOT_TOKEN")
SLACK_WEBHOOK_URL = _env("SLACK_WEBHOOK_URL")
SLACK_CHANNEL = _env("SLACK_CHANNEL", "team-tooling-experience")

TEAMS_CONFIG = _env("TEAMS_CONFIG", "teams.json")
TEAM_DISPLAY_NAME = _env("TEAM_DISPLAY_NAME")
JIRA_TEAM = _env("JIRA_TEAM", "RHAI Tooling Experience")
MILESTONES_FILE = _env("MILESTONES_FILE", ".run/milestones.built.json")

WEB_HOST = _env("WEB_HOST", "127.0.0.1")
WEB_PORT = int(_env("WEB_PORT", "8080") or "8080")

DRY_RUN = _env("DRY_RUN", "false").lower() in ("true", "1", "yes")

RHAI_PRODUCT_ID = 3184
RHAI_ZSTREAM_ID = 3371
JIRA_PROJECT = "RHAISTRAT"

COLOR_STATUS_FIELD = "customfield_10712"
STATUS_SUMMARY_FIELD = "customfield_10814"
CONTRIBUTORS_FIELD = "customfield_10466"
