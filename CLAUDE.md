# te-release-radar

Weekly Slack bot that posts a visual release status report to #team-tooling-experience every Wednesday morning EST.

**Jira ticket**: [RHAIENG-6665](https://redhat.atlassian.net/browse/RHAIENG-6665)

## What it does

1. Resolves current and next RHOAI releases from Product Pages (or fallback schedule)
2. Queries Jira RHAISTRAT for Features/Initiatives belonging to team "RHAI Tooling Experience"
3. Generates a timeline PNG image showing milestones and features
4. Posts the image + feature detail text to Slack

## Running

```bash
source .venv/bin/activate
python -m src.main --dry-run        # prints output + saves output.png
python -m src.main                  # posts to Slack
python -m src.main --channel test   # override channel
```

## Architecture

```
src/
├── main.py           # CLI entry point, orchestrates the flow
├── config.py         # All settings via env vars
├── product_pages.py  # Product Pages REST API client (stubbed until service account ready)
├── jira_client.py    # Jira Cloud REST API client (redhat.atlassian.net)
├── slack_bot.py      # Formats feature text + uploads image via Slack API
├── timeline.py       # Generates timeline PNG with matplotlib
└── models.py         # Dataclasses: Release, Milestone, Feature, ReleaseReport
```

## Auth

- **Jira**: API token from macOS keychain (acli entry), Basic auth with email + token against `redhat.atlassian.net`
- **Product Pages**: Service account token (not yet set up) — falls back to hardcoded schedule
- **Slack**: Bot OAuth token via `SLACK_BOT_TOKEN` env var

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
- MCP server configured at user scope for interactive exploration
- REST API endpoints not yet discovered — needs service account setup
- Milestone flags: Planning Freeze = `["freeze","planning"]`, Feature Freeze = `["feature","freeze"]`, Code Freeze = `["code","freeze"]`
- Feature Freeze only exists on GA milestones, not EA1/EA2

## Fix version naming

Jira fix versions match Product Pages schedule task names: `"3.5 GA RHOAI RELEASE"`, `"3.6 EA1 RHOAI RELEASE"`, etc.

## Current release logic

- Current release = the one with the nearest upcoming RHOAI GA
- Next release = the release after that (first upcoming EA or GA)
