---
name: run-weekly-release-radar
description: >-
  Runs the te-release-radar weekly Slack post with a deterministic Product Pages
  MCP pull, validation hooks, and archive comparison. Use when the user asks to
  run, post, or publish the weekly release status report, release radar, or
  tooling experience status. Never improvises milestone data.
---

# Run Weekly Release Radar

Posts to `#forum-aaiet-tooling-experience`. Repo: `te-release-radar`.

**Never filter, transform, or guess milestones.** MCP pull → verify → build → dry-run → validate → user confirms → post → archive.

Project hooks block live posts without `.run/validation.passed`.

## Hard stops

| Condition | Action |
|-----------|--------|
| `productpages` MCP unavailable | Run `abort.py`, exit — do not continue |
| User asked for DM and Slack MCP unavailable | Stop — tell user to enable Slack MCP; never use webhook/bot token for DMs |
| Any Slack post to singlarity workspace | Forbidden — Red Hat Slack only (`U09RJFWDHT9` for DMs via Slack MCP) |
| `verify_pp_pull.py` fails | Stop — MCP pull missing or invalid |
| `build_milestones.py` fails | Stop |
| `validate_output.py` fails | Stop — do not post |
| No prior archive in `archive/` before today | Stop — import last week's post first |
| User has not confirmed dry-run | Stop |

## Workflow

```
- [ ] 1. Verify MCP (GetMcpTools)
- [ ] 2. MCP pull → .run/pp_tasks_raw.json
- [ ] 3. verify_pp_pull.py
- [ ] 4. build_milestones.py → .run/milestones.built.json
- [ ] 5. Dry-run → .run/dry_run_output.txt
- [ ] 6. validate_output.py (vs last archive/) → .run/validation.passed
- [ ] 7. User confirms
- [ ] 8. Post (hook checks validation.passed)
- [ ] 9. archive_post.py → archive/YYYY-MM-DD/  (required for next week)
```

### Step 1: Verify MCP

```
GetMcpTools → server: "productpages"
```

If missing, needs auth, or call fails:

```bash
python .cursor/skills/run-weekly-release-radar/scripts/abort.py \
  --reason "productpages MCP not available"
```

**Stop immediately.** Do not use Jira, examples, or reconstructed data.

### Step 2: MCP pull

Call `list_schedule_tasks` on `productpages`. Parameters: [reference.md](reference.md).

`date_finish__gte` = output of `date +%Y-%m-%d`.

Save **verbatim** response to `.run/pp_tasks_raw.json`.

### Step 3: Verify pull

```bash
mkdir -p .run
python .cursor/skills/run-weekly-release-radar/scripts/verify_pp_pull.py .run/pp_tasks_raw.json
```

### Step 4: Build milestones

```bash
source .venv/bin/activate
python .cursor/skills/run-weekly-release-radar/scripts/build_milestones.py \
  .run/pp_tasks_raw.json \
  -o .run/milestones.built.json \
  --today "$(date +%Y-%m-%d)" \
  --summary
```

### Step 5: Dry-run

```bash
DRY_RUN=true python -m src.main --dry-run \
  --milestones-file .run/milestones.built.json \
  2>&1 | tee .run/dry_run_output.txt
```

### Step 6: Validate against last week's archive

Compares against the most recent `archive/YYYY-MM-DD/` folder **before today** (not a static fixture):

```bash
python .cursor/skills/run-weekly-release-radar/scripts/validate_output.py \
  --post .run/dry_run_output.txt \
  --milestones .run/milestones.built.json \
  --archive-dir archive
```

Exit code `2` → stop. On success writes `.run/validation.passed`.

### Step 7: User confirms

Show full dry-run output. Ask user to confirm post.

### Step 8: Post

**Production channel** (`#forum-aaiet-tooling-experience`):

```bash
DRY_RUN=false python -m src.main \
  --channel forum-aaiet-tooling-experience \
  --milestones-file .run/milestones.built.json
```

**DM to user:** Slack MCP only (`send_dm`) on Red Hat Slack → `U09RJFWDHT9`. Never webhook, bot token, or `src.main --channel`. If Slack MCP is not configured, stop — do not substitute. **Never singlarity workspace.**

### Step 9: Archive for next week (required)

```bash
python .cursor/skills/run-weekly-release-radar/scripts/archive_post.py \
  --post .run/dry_run_output.txt \
  --milestones .run/milestones.built.json \
  --pp-tasks .run/pp_tasks_raw.json \
  --archive-dir archive
```

Saves to `archive/YYYY-MM-DD/`. Next week's validation compares against this folder.

## Hooks (`.cursor/hooks.json`)

- **block-unvalidated-post** — denies live `src.main` without `.run/validation.passed`
- **block-handbuilt-milestones** — denies hand-written `milestones.json`

## Scripts

| Script | Purpose |
|--------|---------|
| `abort.py` | Fail fast when MCP unavailable |
| `verify_pp_pull.py` | Validate raw MCP artifact |
| `build_milestones.py` | Deterministic milestone build |
| `validate_output.py` | Compare with previous `archive/` entry |
| `archive_post.py` | Save post for next week's comparison |

## Additional resources

[reference.md](reference.md) | [archive/README.md](../../../archive/README.md)
