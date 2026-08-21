# te-release-radar

Weekly Slack bot that posts RHOAI release status reports to team Slack channels.

Each team gets its own Jira-filtered report (milestones are shared; features are filtered by Jira team name).

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
make install
cp .env.example .env   # fill in credentials
cp teams.json.example teams.json
```

## Onboarding a new team

1. **Add your Slack channel** to the shared Slack app's incoming webhook (Red Hat workspace). Copy the webhook URL.
2. **Add a team entry** to `teams.json` (copy from `teams.json.example`):
   - `display_name` — shown in the post title (e.g. `"Platform Engineering"`)
   - `jira_team` — exact Jira team field value on RHAISTRAT Features/Initiatives (e.g. `"RHAI Platform Engineering"`)
   - `slack_channel` — channel name for logging (e.g. `"forum-aaiet-platform"`)
   - `webhook_env` — name of the env var holding the webhook URL (e.g. `"SLACK_WEBHOOK_PLATFORM"`)
3. **Set the webhook URL** in `.env`:
   ```bash
   SLACK_WEBHOOK_PLATFORM=https://hooks.slack.com/services/...
   ```
4. **Dry-run** your team:
   ```bash
   python -m src.main --dry-run --team your-team-id --milestones-file milestones.json
   ```
5. **Post to all enabled teams** (each gets its own Jira-filtered report):
   ```bash
   python -m src.main --milestones-file milestones.json
   ```

### Local dev (no Product Pages service account)

```bash
cp milestones.json.example milestones.json
python -m src.main --dry-run --milestones-file milestones.json
```

### Post to Slack

```bash
python -m src.main --milestones-file milestones.json          # all teams in teams.json
python -m src.main --team tooling-experience --milestones-file milestones.json  # one team
python -m src.main --teams-config teams.json.example --dry-run --milestones-file milestones.json
```

## Configuration

| File | Purpose |
|------|---------|
| `teams.json` | Team list: display name, Jira team, Slack channel, webhook env var |
| `teams.json.example` | Example with Tooling Experience |
| `.env` | Jira credentials + per-team webhook URLs (`SLACK_WEBHOOK_*`) |

Legacy single-team mode still works with `JIRA_TEAM` + `SLACK_WEBHOOK_URL` in `.env` when `teams.json` is absent.

## Web timeline

Interactive timeline with clickable Jira links in the browser:

```bash
make web
# open http://127.0.0.1:8080/?team=tooling-experience
```

- **Team filter:** `/?team=<id>` (bookmarkable) or dropdown on the page — visiting `/` redirects to the first team
- **Today anchor:** always uses current date in **US Eastern (EST/EDT)** at load time
- **Timeline span:** web shows **7** upcoming milestone dates; Slack shows **3**
- **Same-day merge:** if the first milestone is today, it appears under the **Today** column (not a separate date); then the next N dates follow
- **JSON API:** `/api/report?team=<id>` and `/api/teams`
- **Milestones:** reads `.run/milestones.built.json` (or `MILESTONES_FILE`) — run the MCP build step first

## Cursor

This repo is set up for Cursor out of the box:

| File | Purpose |
|------|---------|
| `AGENTS.md` | Full agent runbook — **includes never-improvise rules** |
| `.cursor/skills/run-weekly-release-radar/` | Deterministic weekly post workflow |
| `.cursor/rules/` | Auto-loaded project context for the AI |
| `.cursor/mcp.json` | Product Pages MCP server |
| `.vscode/tasks.json` | **Terminal → Run Task** — dry run, open presentation |
| `.vscode/launch.json` | **Run and Debug** — step through the bot |

**First-time setup in Cursor:**

1. Open the folder — accept the Python extension recommendation
2. **Settings → Tools & MCP** — enable **productpages** and authenticate (OAuth)
3. **Terminal → Run Task → Dry run (example milestones)** to verify the bot (test only — not for production posts)

**Weekly post:** Ask the agent to "run weekly release radar" — it must pull from Product Pages MCP, dry-run, and wait for your confirmation before posting.

## Docs

- [`AGENTS.md`](AGENTS.md) — operational runbook for Cursor (milestones workflow, Jira fields, PP flags)
- [`CLAUDE.md`](CLAUDE.md) — same runbook for Claude Code users
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — data flow and API details
- [`PRESENTATION.md`](PRESENTATION.md) / [`PRESENTATION.html`](PRESENTATION.html) — stakeholder overview
- [`TODO.md`](TODO.md) — backlog

## Jira

[RHAIENG-6665](https://redhat.atlassian.net/browse/RHAIENG-6665)
