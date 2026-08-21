# Run Weekly Release Radar — Reference

## Constants

| Key | Value |
|-----|-------|
| MCP server | `productpages` |
| MCP tool | `list_schedule_tasks` |
| Release IDs | `3358` (3.5), `3365` (3.6) |
| Slack channel | `forum-aaiet-tooling-experience` (Red Hat workspace) |
| User Slack ID (DM) | `U09RJFWDHT9` — Slack MCP only; never singlarity |
| Raw artifact | `.run/pp_tasks_raw.json` |
| Built milestones | `.run/milestones.built.json` |
| Dry-run output | `.run/dry_run_output.txt` |
| Validation stamp | `.run/validation.passed` |
| Archive root | `archive/YYYY-MM-DD/` |

## Archive comparison

Validation uses the **most recent `archive/YYYY-MM-DD/` folder before today's post date**.

- This week (Aug 18) → compares against `archive/2026-08-12/` (last week's Slack post)
- Next week → compares against `archive/2026-08-18/` (after this week's post is archived)

No static fixtures. If no prior archive exists, validation fails.

## MCP parameters

```json
{
  "entity_id__in": [3358, 3365],
  "date_finish__gte": "<YYYY-MM-DD from date +%Y-%m-%d>",
  "q": "RHOAI",
  "ordering": ["date_finish"]
}
```

## MCP failure

```bash
python .cursor/skills/run-weekly-release-radar/scripts/abort.py \
  --reason "productpages MCP not available"
```

## Validation rules

**Errors (block post):**
- No prior archive before today
- Missing title or timeline in dry-run output
- No freeze milestones in built data
- Milestone date changed vs last archive for same milestone name
- Upcoming freeze milestones from last post are missing

**Warnings (shown, do not block):**
- Countdown drift >1 day vs expected weekly decrement

## Archive layout

```
archive/2026-08-18/
├── post.txt
├── milestones.json
├── pp_tasks_raw.json
└── metadata.json
```

## Forbidden data sources

Never use for production posts:
- Jira fix version `releaseDate`
- `milestones.json.example`
- Static fixture dates
- Agent-inferred dates
