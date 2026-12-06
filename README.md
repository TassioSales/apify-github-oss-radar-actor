# GitHub Trending AI & Open-Source Repositories Intelligence Scraper

Zero-proxy Apify Python Actor (`apify>=4.0.0`) that monitors trending AI agents, MCP servers, developer frameworks, and high-growth open-source repositories via the official GitHub REST Search API.

## Key Capabilities
- Custom GitHub Search queries (`topic:ai-agent stars:>500`, `mcp server`, etc.) with optional `language` filtering.
- Ranks repositories by `stars`, `updated`, or `forks` and extracts license, open issues count, topics, and latest push timestamp.
- Built for VC/OSS deal sourcing, developer newsletters, and **n8n** / **Make** AI radar automations.

## Local Quickstart & Tests
```bash
pip install -r requirements.txt
python -m src --dry-run
pytest -q
```
