"""Unit and live smoke tests for GitHub OSS Radar Actor."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from src.main import build_search_query, fetch_github_oss_radar, normalize_repo

ROOT = Path(__file__).resolve().parents[1]


def test_actor_schemas_are_valid_json() -> None:
    actor_cfg = json.loads((ROOT / ".actor" / "actor.json").read_text(encoding="utf-8"))
    out_cfg = json.loads((ROOT / ".actor" / "output_schema.json").read_text(encoding="utf-8"))
    inp_cfg = json.loads((ROOT / ".actor" / "input_schema.json").read_text(encoding="utf-8"))
    ds_cfg = json.loads((ROOT / ".actor" / "dataset_schema.json").read_text(encoding="utf-8"))

    assert actor_cfg["actorSpecification"] == 1
    assert out_cfg["actorOutputSchemaVersion"] == 1
    assert inp_cfg["schemaVersion"] == 1
    assert "overview" in ds_cfg["views"]


def test_query_builder_and_normalizer() -> None:
    assert build_search_query("mcp", "python") == "mcp language:python"
    assert build_search_query("mcp language:ts", "python") == "mcp language:ts"

    row = normalize_repo(
        {
            "full_name": "org/ai-agent",
            "description": "Fast agent",
            "language": "Python",
            "stargazers_count": 1200,
            "forks_count": 90,
            "open_issues_count": 14,
            "license": {"spdx_id": "MIT"},
            "topics": ["ai-agent", "python"],
            "pushed_at": "2026-12-06T00:00:00Z",
            "html_url": "https://github.com/org/ai-agent",
        },
        rank=1,
        fetched_at="2026-12-06T00:00:00Z",
    )
    assert row["rank"] == 1
    assert row["license"] == "MIT"
    assert row["stars"] == 1200


@pytest.mark.asyncio
async def test_fetch_github_oss_radar_mocked() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "full_name": "demo/agent-x",
                        "language": "TypeScript",
                        "stargazers_count": 800,
                        "forks_count": 40,
                        "open_issues_count": 5,
                        "topics": ["ai-agent"],
                        "html_url": "https://github.com/demo/agent-x",
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        rows = await fetch_github_oss_radar(query="ai-agent", sort="stars", max_repos=5, client=client)

    assert len(rows) == 1
    assert rows[0]["full_name"] == "demo/agent-x"
    assert rows[0]["stars"] == 800


@pytest.mark.asyncio
async def test_live_github_oss_radar_smoke() -> None:
    rows = await fetch_github_oss_radar(query="topic:ai-agent stars:>500", max_repos=3)
    assert len(rows) >= 1
    assert rows[0]["full_name"]
