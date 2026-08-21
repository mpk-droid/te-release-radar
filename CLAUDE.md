# te-release-radar

> **Using Cursor?** See [`AGENTS.md`](AGENTS.md) — same runbook with Cursor-specific MCP and task instructions.

Weekly Slack bot that posts a release status report to #forum-aaiet-tooling-experience every Wednesday morning EST.

**Jira ticket**: [RHAIENG-6665](https://redhat.atlassian.net/browse/RHAIENG-6665)
**Service account ticket**: [RHAIENG-6898](https://redhat.atlassian.net/browse/RHAIENG-6898)
**Repo**: [mpk-droid/te-release-radar](https://github.com/mpk-droid/te-release-radar)

## What it does

1. Resolves RHOAI releases and milestones from Product Pages
2. Queries Jira RHAISTRAT for Features/Initiatives belonging to team "RHAI Tooling Experience"
3. Generates a text-based timeline (code block + mrkdwn) showing milestones and features
4. Posts to Slack via incoming webhook or bot token

## Running

```bash
source .venv/bin/activate

# Production (with PP service account)
python -m src.main --dry-run

# Local dev (with MCP-generated milestones file)
python -m src.main --dry-run --milestones-file milestones.json

# Post to Slack
python -m src.main --milestones-file milestones.json
python -m src.main --channel test   # override channel
```

## Weekly run procedure (until service account is ready)

Until the Product Pages OIDC service account is set up, milestones must be pulled via the Product Pages MCP server. Follow these steps exactly:

### Step 1: Pull milestones from Product Pages MCP

Call `mcp__productpages__list_schedule_tasks` with these parameters:
```
entity_id__in: [3358, 3365]
date_finish__gte: <today's date, YYYY-MM-DD>
q: "RHOAI"
ordering: ["date_finish"]
```

### Step 2: Filter and write milestones.json

From the MCP response, include only tasks with these flags:
- `["freeze", "planning"]` → milestone_type: "Planning Freeze"
- `["feature", "freeze"]` → milestone_type: "Feature Freeze"
- `["code", "freeze"]` → milestone_type: "Code Freeze"
- `["ga", ...]` (contains "ga") → milestone_type: "Release"

Skip tasks with only `["launch"]`, `["development"]`, or no relevant flags.

Group by sub-release (EA1, EA2, GA) based on the task name prefix (e.g. "3.6 EA1 ...").

Write to `milestones.json` with this structure:
```json
[
  {
    "release_id": 3358,
    "release_name": "Red Hat AI 3.5",
    "shortname": "rhai-3.5",
    "fix_version_name": "3.5 GA RHOAI RELEASE",
    "milestones": [
      {"name": "3.5 GA RHOAI RELEASE", "date": "2026-08-26", "milestone_type": "Release"}
    ]
  }
]
```

The `fix_version_name` must match Jira fix versions exactly: `"<version> <sub-release> RHOAI RELEASE"` (e.g. `"3.6 EA1 RHOAI RELEASE"`).

### Step 3: Run the bot

```bash
source .venv/bin/activate
python -m src.main --dry-run --milestones-file milestones.json
```

The bot auto-deletes milestones.json after reading to prevent stale reuse.

### Step 4: Post to Slack

Send the output to the Slack channel via `mcp__slack__post_message` or `mcp__slack__send_dm`.

**Red Hat Slack only** — never the singlarity test workspace. User's Slack ID: `U09RJFWDHT9` (DMs via Slack MCP only).

## Architecture

```
src/
├── main.py           # CLI entry point, orchestrates the flow
├── config.py         # All settings via env vars
├── product_pages.py  # Product Pages REST API client (pp.engineering.redhat.com/api/v7)
├── jira_client.py    # Jira Cloud REST API client (redhat.atlassian.net)
├── slack_bot.py      # Formats mrkdwn message + posts via webhook or bot token
├── timeline.py       # Generates text-based timeline (code block)
└── models.py         # Dataclasses: Release, Milestone, Feature, ReleaseReport
```

## Auth

- **Jira**: API token from macOS keychain (acli entry), Basic auth with email + token against `redhat.atlassian.net`
- **Product Pages**: OIDC service account (`OIDC_CLIENT_ID` + `OIDC_CLIENT_SECRET`) for JWT tokens from `auth.redhat.com` — pending setup. Locally, use `--milestones-file` with MCP-pulled data.
- **Slack**: Incoming webhook (`SLACK_WEBHOOK_URL`) or bot token (`SLACK_BOT_TOKEN`)

## Jira field IDs (RHAISTRAT project)

| Field | ID | Notes |
|-------|-----|-------|
| Color Status | `customfield_10712` | Select: Green/Yellow/Red |
| Status Summary | `customfield_10814` | ADF rich text |
| Team | `customfield_10001` | e.g. "RHAI Tooling Experience" |
| Contributors | `customfield_10466` | Array of users |

## JQL note

The `team = "RHAI Tooling Experience"` JQL filter does NOT work via REST API or MCP. The bot fetches all Features/Initiatives for a fix version and filters by team in Python code.

## Product Pages

- Product: "Red Hat AI" (id: 3184, shortname: `rhai`)
- Releases: 3.5 (id: 3358), 3.6 (id: 3365), Z-Stream (id: 3371 — excluded)
- REST API: `https://pp.engineering.redhat.com/api/v7/`
- Auth: OIDC JWT (5-min tokens) via `auth.redhat.com/auth/realms/EmployeeIDP/protocol/openid-connect/token`
- MCP server configured at user scope for interactive exploration
- Milestone flags: Planning Freeze = `["freeze","planning"]`, Feature Freeze = `["feature","freeze"]`, Code Freeze = `["code","freeze"]`, Release = `["ga"]`
- Feature Freeze only exists on GA milestones, not EA1/EA2

## Fix version naming

Jira fix versions match Product Pages schedule task names: `"3.5 GA RHOAI RELEASE"`, `"3.6 EA1 RHOAI RELEASE"`, etc.

## Timeline format

The bot generates a text-based timeline using a code block (monospace alignment) + mrkdwn feature list:
- Same-day milestones are stacked under one date column
- Shows next 3 distinct date positions across all releases
- Color-coded dots (green/yellow/red) for feature status in the mrkdwn section
