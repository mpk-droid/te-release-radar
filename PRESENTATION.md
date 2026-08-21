# TE Release Radar

A weekly Slack bot that posts a consolidated release status update for the RHAI Tooling Experience team.

It pulls release milestones from Product Pages, feature status from Jira, and posts a single timeline + status summary to Slack every Wednesday.

---

## Why?

Release planning data lives in different places:

- **Dates and milestones** → Product Pages
- **Features and status** → Jira
- **Team coordination** → Slack

We built this to bring everything into Slack in one consolidated view — so the team doesn't have to check three tools to know where things stand.

---

## How it works

```mermaid
flowchart LR
    PP["Product Pages<br/>(milestones)"] --> App["TE Release Radar"]
    Jira["Jira<br/>(features)"] --> App
    App --> Slack["Slack"]
```

---

## Questions

1. What is the goal of release radar?
2. Are you already using service accounts? If so, can we share it?
3. Opportunities to collaborate?
