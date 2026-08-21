# te-release-radar

Weekly Slack bot that posts a release status report to #forum-aaiet-tooling-experience every Wednesday morning EST.

**Jira ticket**: [RHAIENG-6665](https://redhat.atlassian.net/browse/RHAIENG-6665)
**Service account ticket**: [RHAIENG-6898](https://redhat.atlassian.net/browse/RHAIENG-6898)
**Repo**: [mpk-droid/te-release-radar](https://github.com/mpk-droid/te-release-radar)

## Agent rules — never improvise

**When running or posting the weekly report, follow these rules without exception:**

1. **Always pull milestones from the `productpages` MCP server.** This is the only valid source for milestone dates and types (Code Freeze, Planning Freeze, Release, etc.).
2. **Never substitute data on your own.** Do not use Jira fix version dates, `milestones.json.example`, cached files, guessed dates, or reconstructed data from prior Slack posts.
3. **Stop if MCP is unavailable.** If the `productpages` MCP server is not connected or authenticated, **stop and tell the user** to enable it in **Settings → Tools & MCP**. Do not proceed with a workaround.
4. **Deterministic run only.** Follow the **run-weekly-release-radar** skill end-to-end:
   - MCP pull → `verify_pp_pull.py` → `build_milestones.py` → dry-run → `validate_output.py` → user confirms → post → `archive_post.py`
   - Hooks block live posts without `.run/validation.passed`
5. **Dry-run before posting.** Always run `--dry-run` first and show the user the output. Only post after explicit confirmation.
6. **Red Hat Slack only.** Never use the singlarity test workspace (local `.env` webhook/bot tokens may point there). **DMs:** Slack MCP only → user `U09RJFWDHT9`. **Channel:** `#forum-aaiet-tooling-experience` on Red Hat Slack.

The agent must **not** filter or transform MCP data by hand. All milestone logic lives in `.cursor/skills/run-weekly-release-radar/scripts/`.

For the full step-by-step workflow, use the **run-weekly-release-radar** skill (`.cursor/skills/run-weekly-release-radar/SKILL.md`).

## What it does

1. Resolves RHOAI releases and milestones from Product Pages
2. Queries Jira RHAISTRAT for Features/Initiatives belonging to team "RHAI Tooling Experience"
3. Generates a text-based timeline (code block + mrkdwn) showing milestones and features
4. Posts to Slack via incoming webhook or bot token

## Running

```bash
source .venv/bin/activate
make install

# Production (with PP service account)
python -m src.main --dry-run

# Local dev (with MCP-generated milestones file)
python -m src.main --dry-run --milestones-file milestones.json

# Post to Slack
python -m src.main --milestones-file milestones.json
python -m src.main --channel test   # override channel
```

In Cursor: **Terminal → Run Task → Dry run (example milestones)** for a quick test.

## Weekly run procedure (until service account is ready)

Until the Product Pages OIDC service account is set up, milestones must be pulled via the **productpages** MCP server (configured in `.cursor/mcp.json`).

### Step 1: Pull milestones from Product Pages MCP

Call the `list_schedule_tasks` tool on the `productpages` MCP server with:

```
entity_id__in: [3358, 3365]
date_finish__gte: <today's date, YYYY-MM-DD>
q: "RHOAI"
ordering: ["date_finish"]
```

### Step 2: Save raw MCP response

Write the verbatim MCP response to `.run/pp_tasks_raw.json`. Do not filter or edit.

### Step 3: Build milestones.json (deterministic script)

```bash
python .cursor/skills/run-weekly-release-radar/scripts/build_milestones.py .run/pp_tasks_raw.json \
  -o milestones.json --today "$(date +%Y-%m-%d)" --summary
```

The script applies flag filtering and grouping — see `src/product_pages.py` (`tasks_to_milestones_entries`).

<details>
<summary>Manual reference (do not apply by hand — use the script)</summary>

From the MCP response, include only tasks with these flags:
- `["freeze", "planning"]` → milestone_type: "Planning Freeze"
- `["feature", "freeze"]` → milestone_type: "Feature Freeze"
- `["code", "freeze"]` → milestone_type: "Code Freeze"
- `["ga", ...]` (contains "ga") → milestone_type: "Release"

Skip tasks with only `["launch"]`, `["development"]`, or no relevant flags.

</details>

### Step 4: Run the bot

```bash
python -m src.main --dry-run --milestones-file milestones.json
```

The bot auto-deletes milestones.json after reading to prevent stale reuse.

### Step 5: Post to Slack

**Channel** (`#forum-aaiet-tooling-experience`): run without `--dry-run`, or use webhook/bot token via `src.main`.

**DM to user:** **Slack MCP only** (`send_dm`) on **Red Hat Slack** → user `U09RJFWDHT9`. Do not use webhook, bot token, or `src.main --channel` for DMs. Slack MCP is not configured yet — stop and ask user to enable it in **Settings → Tools & MCP**.

**Never use the singlarity workspace** for any Slack post (including accidental webhook/bot token from `.env`).

## Architecture

```
src/
├── main.py           # CLI entry point, orchestrates the flow
├── config.py         # All settings via env vars
├── product_pages.py  # Product Pages REST API client (pp.engineering.redhat.com/api/v7)
├── jira_client.py    # Jira Cloud REST API client (redhat.atlassian.net)
├── slack_bot.py      # Formats mrkdwn message + posts via webhook or bot token
├── teams.py          # Multi-team config loader (teams.json)
├── timeline.py       # Generates text-based timeline (code block)
└── models.py         # Dataclasses: Release, Milestone, Feature, ReleaseReport
```

## Auth

- **Jira**: API token in `.env` (`JIRA_API_TOKEN` + `JIRA_USER_EMAIL`), Basic auth against `redhat.atlassian.net`
- **Product Pages**: OIDC service account (`PP_API_TOKEN`) — pending setup. Locally, use `--milestones-file` with MCP-pulled data.
- **Slack**: Red Hat workspace only. Per-team webhooks in `teams.json` + `.env`; DMs via Slack MCP to `U09RJFWDHT9`. **Never singlarity workspace.**

## Multi-team config

Teams are defined in `teams.json` (see `teams.json.example`). Each team entry:

| Field | Purpose |
|-------|---------|
| `id` | CLI filter for `--team` |
| `display_name` | Post title (e.g. `"Tooling Experience"`) |
| `jira_team` | Exact Jira `customfield_10001` value for feature filtering |
| `slack_channel` | Channel name (logging / bot token fallback) |
| `webhook_env` | Env var name for that team's incoming webhook URL |

One run posts to **all enabled teams** — shared milestones, per-team Jira features and webhook.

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
- MCP server: `productpages` in `.cursor/mcp.json` (OAuth on first use)
- Milestone flags: Planning Freeze = `["freeze","planning"]`, Feature Freeze = `["feature","freeze"]`, Code Freeze = `["code","freeze"]`, Release = `["ga"]`
- Feature Freeze only exists on GA milestones, not EA1/EA2

## Fix version naming

Jira fix versions match Product Pages schedule task names: `"3.5 GA RHOAI RELEASE"`, `"3.6 EA1 RHOAI RELEASE"`, etc.

## Timeline format

The bot generates a text-based timeline using a code block (monospace alignment) + mrkdwn feature list:
- Same-day milestones are stacked under one date column
- Shows next 3 distinct date positions across all releases
- Color-coded dots (green/yellow/red) for feature status in the mrkdwn section

## Presentation

- `PRESENTATION.html` — open in browser for stakeholder walkthrough (diagram renders automatically)
- `PRESENTATION.md` — same content; preview in Cursor with **Cmd+Shift+V** (install recommended Mermaid extension)
