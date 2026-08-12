from __future__ import annotations

import argparse
import sys
from datetime import date

from . import config
from . import jira_client
from . import slack_bot
from .models import Milestone, Release, ReleaseReport


def _resolve_releases_from_pp():
    from . import product_pages
    pp = product_pages._client()
    return product_pages.resolve_current_and_next(pp)


def _get_pp_milestones(release_id: int):
    from . import product_pages
    pp = product_pages._client()
    tasks = product_pages.get_schedule_tasks(pp, release_id)
    return product_pages.find_upcoming_milestones(tasks)


def _resolve_releases_fallback(today: date | None = None):
    today = today or date.today()
    current = Release(id=3358, name="Red Hat AI 3.5", shortname="rhai-3.5",
                      fix_version_name="3.5 GA RHOAI RELEASE")
    next_rel = Release(id=3365, name="Red Hat AI 3.6", shortname="rhai-3.6",
                       fix_version_name="3.6 EA1 RHOAI RELEASE")
    m35 = [
        Milestone(name="3.5 GA RHOAI RELEASE", date=date(2026, 8, 19),
                  days_remaining=(date(2026, 8, 19) - today).days, milestone_type="GA Release"),
    ]
    m36 = [
        Milestone(name="3.6 EA1 RHOAI Code Freeze", date=date(2026, 8, 21),
                  days_remaining=(date(2026, 8, 21) - today).days, milestone_type="Code Freeze"),
        Milestone(name="3.6 EA2 RHOAI Code Freeze", date=date(2026, 9, 18),
                  days_remaining=(date(2026, 9, 18) - today).days, milestone_type="Code Freeze"),
    ]
    return current, next_rel, m35, m36


def run(dry_run: bool = False) -> None:
    today = date.today()

    if config.PP_API_TOKEN:
        print("Resolving releases from Product Pages...")
        current, current_fv, next_rel, next_fv = _resolve_releases_from_pp()
        if not current:
            print("Could not determine current RHOAI release. Exiting.")
            sys.exit(1)
        ms_current = _get_pp_milestones(current.id)
        ms_next = _get_pp_milestones(next_rel.id) if next_rel else []
    else:
        print("No PP_API_TOKEN — using known release schedule.")
        current, next_rel, ms_current, ms_next = _resolve_releases_fallback(today)
        current_fv = current.fix_version_name
        next_fv = next_rel.fix_version_name if next_rel else None

    print(f"Current release: {current.name} (fix version: {current.fix_version_name})")
    if next_rel:
        print(f"Next release: {next_rel.name} (fix version: {next_rel.fix_version_name})")

    jira = jira_client._client()
    reports: list[ReleaseReport] = []

    for release, fv, milestones in [
        (current, current_fv, ms_current),
        (next_rel, next_fv, ms_next),
    ]:
        if not release or not fv:
            continue
        print(f"\nFetching features for {fv}...")
        features = jira_client.get_features(jira, fv)
        done, total, pct = jira_client.compute_completion(features)
        print(f"  Found {total} features ({done} done, {pct:.0f}%)")
        for m in milestones:
            print(f"  Milestone: {m.milestone_type} — {m.date} ({m.days_remaining}d)")

        reports.append(
            ReleaseReport(
                release=release,
                features=features,
                completion_done=done,
                completion_total=total,
                completion_pct=pct,
                next_milestone=milestones[0] if milestones else None,
                milestones=milestones,
            )
        )

    slack_bot.post_report(reports, today=today, dry_run=dry_run)


def main() -> None:
    parser = argparse.ArgumentParser(description="TE Release Radar — weekly status bot")
    parser.add_argument("--dry-run", action="store_true", help="Print message without posting to Slack")
    parser.add_argument("--channel", help="Override Slack channel")
    args = parser.parse_args()

    try:
        from dotenv import load_dotenv
        load_dotenv()
        from . import config as cfg
        cfg.PP_API_TOKEN = cfg._env("PP_API_TOKEN")
        cfg.JIRA_API_TOKEN = cfg._env("JIRA_API_TOKEN")
        cfg.JIRA_USER_EMAIL = cfg._env("JIRA_USER_EMAIL")
        cfg.SLACK_BOT_TOKEN = cfg._env("SLACK_BOT_TOKEN")
        cfg.SLACK_WEBHOOK_URL = cfg._env("SLACK_WEBHOOK_URL")
        cfg.SLACK_CHANNEL = cfg._env("SLACK_CHANNEL", "team-tooling-experience")
        cfg.DRY_RUN = cfg._env("DRY_RUN", "false").lower() in ("true", "1", "yes")
    except ImportError:
        pass

    dry_run = args.dry_run or config.DRY_RUN
    if args.channel:
        config.SLACK_CHANNEL = args.channel

    run(dry_run=dry_run)


if __name__ == "__main__":
    main()
