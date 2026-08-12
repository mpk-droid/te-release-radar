# TODO

## Done
- [x] Project scaffold (pyproject.toml, Makefile, Dockerfile, k8s manifests)
- [x] Data models (Release, Milestone, Feature, ReleaseReport)
- [x] Jira client — queries RHAISTRAT, filters by team in Python, extracts Color Status + Status Summary + Contributors
- [x] Product Pages client — structure ready, falls back to hardcoded schedule when no token
- [x] Slack bot — posts image + feature text with clickable Jira links
- [x] Timeline image generation — matplotlib horizontal timeline with milestones and features
- [x] Main orchestrator with --dry-run and --channel flags
- [x] Live test against real Jira data (3 features: RHAISTRAT-1815, 1948, 1792)

## Next
- [ ] **Product Pages REST API**: Get service account, discover REST endpoints (MCP tools map to unknown REST paths). The product_pages.py client has the right data model but API calls will need updating once endpoints are known.
- [ ] **Slack app**: Create standalone Slack bot app, get OAuth token, install to workspace, test posting to a test channel first
- [ ] **Edge cases**: Handle releases with no features, no future milestones, day-of-milestone display
- [ ] **Status summary parsing**: Some issues have different date formats in the ADF text — the regex `as of (\d{1,2}[-‑]\w{3}[-‑]\d{4})` may miss some
- [ ] **Deploy to OpenShift**: Build container image, push to quay.io, apply CronJob + Secret manifests
- [ ] **"Release Pending" as done**: Currently only `status == "Done"` counts for completion — "Release Pending" should also count (statusCategory = Done)
