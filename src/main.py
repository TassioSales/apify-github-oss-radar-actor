"""GitHub Trending AI & Open-Source Repositories Intelligence Scraper Actor."""

from __future__ import annotations

import logging
import sys
from datetime import UTC, datetime
from typing import Any

import httpx

try:
    from apify import Actor
except ImportError:  # pragma: no cover
    Actor = None

GITHUB_SEARCH_URL = "https://api.github.com/search/repositories"
VALID_SORTS = frozenset({"stars", "updated", "forks"})


def build_search_query(query: str, language: str = "") -> str:
    """Combine base search query with an optional language qualifier."""
    q = str(query or "topic:ai-agent stars:>500").strip() or "topic:ai-agent stars:>500"
    lang = str(language or "").strip()
    if lang and "language:" not in q.lower():
        q = f"{q} language:{lang}"
    return q


def normalize_repo(raw: dict[str, Any], rank: int, fetched_at: str) -> dict[str, Any]:
    """Normalize a GitHub repository search item into a structured dataset row."""
    lic = raw.get("license") if isinstance(raw.get("license"), dict) else {}
    topics = raw.get("topics") if isinstance(raw.get("topics"), list) else []
    return {
        "rank": rank,
        "full_name": str(raw.get("full_name") or "").strip(),
        "description": str(raw.get("description") or "").strip(),
        "language": str(raw.get("language") or "Unknown"),
        "stars": int(raw.get("stargazers_count") or 0),
        "forks": int(raw.get("forks_count") or 0),
        "open_issues": int(raw.get("open_issues_count") or 0),
        "license": str(lic.get("spdx_id") or lic.get("name") or ""),
        "topics": [str(t) for t in topics if t],
        "pushed_at": str(raw.get("pushed_at") or ""),
        "html_url": str(raw.get("html_url") or ""),
        "fetched_at_utc": fetched_at,
    }


async def fetch_github_oss_radar(
    query: str = "topic:ai-agent stars:>500",
    language: str = "",
    sort: str = "updated",
    max_repos: int = 25,
    github_token: str = "",
    logger: logging.Logger | None = None,
    client: httpx.AsyncClient | None = None,
) -> list[dict[str, Any]]:
    """Query GitHub Search API and normalize ranked repository intelligence."""
    log = logger or logging.getLogger("GithubOssRadarActor")
    full_q = build_search_query(query, language)
    sort_val = sort.strip().lower() if isinstance(sort, str) else "updated"
    if sort_val not in VALID_SORTS:
        sort_val = "updated"
    limit = max(1, min(100, int(max_repos)))

    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; GithubOssRadarActor/1.0)",
        "Accept": "application/vnd.github.v3+json",
    }
    if github_token and github_token.strip():
        headers["Authorization"] = f"Bearer {github_token.strip()}"

    owns_client = client is None
    http = client or httpx.AsyncClient(headers=headers, timeout=20.0)
    fetched_at = datetime.now(UTC).isoformat()
    results: list[dict[str, Any]] = []

    try:
        resp = await http.get(
            GITHUB_SEARCH_URL,
            params={"q": full_q, "sort": sort_val, "order": "desc", "per_page": limit},
            headers=headers,
        )
        if resp.status_code != 200:
            log.warning("GitHub Search HTTP %s: %s", resp.status_code, resp.text[:200])
            return results
        payload = resp.json()
        items = payload.get("items") if isinstance(payload, dict) else None
        if isinstance(items, list):
            for idx, repo in enumerate(items[:limit], 1):
                if isinstance(repo, dict):
                    results.append(normalize_repo(repo, idx, fetched_at))
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("GitHub Search failed: %s", exc)
    finally:
        if owns_client:
            await http.aclose()

    return results


async def main() -> None:
    """Actor entrypoint supporting Apify runtime and --dry-run local smoke testing."""
    if Actor is None or "--dry-run" in sys.argv:
        logging.basicConfig(level=logging.INFO)
        rows = await fetch_github_oss_radar(max_repos=5)
        print(f"Dry-run fetched {len(rows)} GitHub repositories.")
        for item in rows:
            print(f"  - #{item['rank']} {item['full_name']} ({item['stars']} stars, {item['language']})")
        return

    async with Actor:
        inp = await Actor.get_input() or {}
        Actor.log.info("Starting GitHub OSS Radar Scraper with query=%r", inp.get("query"))
        records = await fetch_github_oss_radar(
            query=str(inp.get("query") or "topic:ai-agent stars:>500"),
            language=str(inp.get("language") or ""),
            sort=str(inp.get("sort") or "updated"),
            max_repos=int(inp.get("maxRepos", 25)),
            github_token=str(inp.get("githubToken") or ""),
            logger=Actor.log,
        )
        if records:
            await Actor.push_data(records)
        Actor.log.info("Done! Pushed %d repositories.", len(records))
