from __future__ import annotations

import httpx

from . import config
from .models import Feature

_SEARCH_URL = "/rest/api/3/search/jql"


def _client() -> httpx.Client:
    return httpx.Client(
        base_url=config.JIRA_BASE_URL,
        auth=(config.JIRA_USER_EMAIL, config.JIRA_API_TOKEN),
        headers={"Accept": "application/json"},
        timeout=30,
    )


def _extract_plain_text(adf: dict | None) -> str | None:
    if not adf or not isinstance(adf, dict):
        return None
    texts: list[str] = []
    _walk_adf(adf, texts)
    return " ".join(texts).strip() or None


def _walk_adf(node: dict | list, texts: list[str]) -> None:
    if isinstance(node, list):
        for item in node:
            _walk_adf(item, texts)
        return
    if isinstance(node, dict):
        if node.get("type") == "text":
            texts.append(node.get("text", ""))
        if node.get("type") == "hardBreak":
            texts.append("\n")
        for child in node.get("content", []):
            _walk_adf(child, texts)


TEAM_FIELD = "customfield_10001"


def get_features(
    client: httpx.Client,
    fix_version: str,
    team: str = config.JIRA_TEAM,
) -> list[Feature]:
    jql = (
        f'project = {config.JIRA_PROJECT} '
        f'AND issuetype in (Feature, Initiative) '
        f'AND fixVersion = "{fix_version}"'
    )
    fields = [
        "summary",
        "status",
        TEAM_FIELD,
        config.COLOR_STATUS_FIELD,
        config.STATUS_SUMMARY_FIELD,
        config.CONTRIBUTORS_FIELD,
    ]
    params = {
        "jql": jql,
        "fields": ",".join(fields),
        "maxResults": 100,
    }
    resp = client.get(_SEARCH_URL, params=params)
    resp.raise_for_status()
    data = resp.json()

    features: list[Feature] = []
    for issue in data.get("issues", []):
        f = issue["fields"]
        issue_team = f.get(TEAM_FIELD)
        team_name = issue_team.get("name", "") if isinstance(issue_team, dict) else ""
        if team and team_name != team:
            continue
        color_field = f.get(config.COLOR_STATUS_FIELD)
        color_status = color_field.get("value") if isinstance(color_field, dict) else None
        status_summary = _extract_plain_text(f.get(config.STATUS_SUMMARY_FIELD))
        contributors_field = f.get(config.CONTRIBUTORS_FIELD) or []
        contributors = [u.get("displayName", "") for u in contributors_field if isinstance(u, dict)]
        features.append(
            Feature(
                key=issue["key"],
                summary=f.get("summary", ""),
                color_status=color_status,
                status_summary=status_summary,
                status=f.get("status", {}).get("name", "Unknown"),
                contributors=contributors,
                url=f"{config.JIRA_BASE_URL}/browse/{issue['key']}",
            )
        )
    return features


def compute_completion(features: list[Feature]) -> tuple[int, int, float]:
    total = len(features)
    if total == 0:
        return 0, 0, 0.0
    done = sum(1 for f in features if f.status == "Done")
    pct = round((done / total) * 100, 1)
    return done, total, pct
