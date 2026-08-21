# Release Radar Post Archive

One folder per weekly post: `archive/YYYY-MM-DD/`

Each archive contains:
- `post.txt` — Slack message as posted
- `milestones.json` — built milestones used for that run
- `pp_tasks_raw.json` — Product Pages MCP pull (when available)
- `metadata.json` — milestone summary for validation comparisons

**Validation** compares the current dry-run against the most recent archive **before today's date**.

After each successful post, run `archive_post.py` so next week's run can compare against it.
