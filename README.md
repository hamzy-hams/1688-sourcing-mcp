<p align="center">
  <img src="https://raw.githubusercontent.com/hamzy-hams/1688-sourcing-mcp/main/assets/icon.png" alt="1688 AI Sourcing & Factory Intelligence" width="96" height="96" />
</p>

# `1688-sourcing-mcp` — 1688 Factory Verification & True USD Sourcing (CLI, Zero-MCP Skill, OpenAPI & MCP)

[![PyPI version](https://img.shields.io/pypi/v/1688-sourcing-mcp?color=blue&label=PyPI)](https://pypi.org/project/1688-sourcing-mcp/)
[![Official MCP Registry](https://img.shields.io/badge/MCP_Registry-io.github.hamzy--hams%2F1688--sourcing--mcp-blue)](https://registry.modelcontextprotocol.io)
[![Glama MCP Score](https://glama.ai/mcp/servers/hamzy-hams/1688-sourcing-mcp/badges/score.svg)](https://glama.ai/mcp/servers/hamzy-hams/1688-sourcing-mcp)
[![mcptry status & score](https://mcptry.com/badge/io.github.hamzy-hams/1688-sourcing-mcp.svg)](https://mcptry.com/servers/io.github.hamzy-hams/1688-sourcing-mcp)
[![n8n Workflows](https://img.shields.io/badge/n8n-Importable%20Workflows-EA4B71?logo=n8n)](https://github.com/hamzy-hams/1688-sourcing-mcp/tree/main/workflows)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Python%20Stdlib)-brightgreen)](https://github.com/hamzy-hams/1688-sourcing-mcp/blob/main/pyproject.toml)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-hamzy-hams-1688-sourcing-mcp-48928cb9/badge.svg)](https://www.tensorblock.co/mcp/servers/github-hamzy-hams-1688-sourcing-mcp-48928cb9)


**100% zero-dependency Python CLI (`1688-sourcing`), Zero-MCP Agent Skill (~40 idle tokens), OpenAPI 3.1 Action, and stdio MCP server** wrapping the Apify 1688 sourcing suite: [**1688 Scraper & Factory Verifier (`hamyhams/1688-ai-sourcing-factory-intelligence`)**](https://apify.com/hamyhams/1688-ai-sourcing-factory-intelligence) and [**1688 Reverse Image Factory Finder (`hamyhams/1688-reverse-image-factory-finder`)**](https://apify.com/hamyhams/1688-reverse-image-factory-finder).

Search 1688.com in plain English or Chinese, filter out 30%-markup trading companies (`经销批发`) **before billing ($0)**, strip `¥0.01` / `¥1` deposit & spare-part bait SKUs, deduplicate to **1 best offer per unique factory**, and get clean B2B English specs + true wholesale USD tiers + landed air/sea freight estimates—without 1688 login cookies or Chinese proxy setup.

> **Free $5/Month Apify Credit Included:** Every free Apify account includes **$5.00/month** in platform usage—enough for **~1,400 full factory audits** (`$0.0035/offer`) or **5,000 wholesale search cards** (`$0.001/card`). Grab your token at [Apify Console → Settings → Integrations](https://console.apify.com/settings/integrations).

---

## Head-to-Head Benchmark (78 Live 1688 FBA Listings Audited)

| Sourcing & Cost Metric | Legacy BYO-Proxy Scrapers (`$4.99–$7.98/1k`) | Generic MT Scrapers (`~$2.90/1k`) | **`1688-sourcing-mcp` (`v0.3.0`)** |
|---|---|---|---|
| **Chinese Proxy / 1688 Login** | Buyer must supply CN proxy (`+$10–$30/mo`) | Included | **Included (`$0` setup, `$0` start fee)** |
| **Trading Middlemen (`经销批发`)** | Billed at full price (`0%` filtered) | Billed at full price (`0%` filtered) | **Pre-filtered at `$0` (`0–100` Factory Score)** |
| **¥1 Deposit & Spare-Part Bait SKUs** | Corrupts `minPrice` (`¥0.01` / `¥1.00`) | Corrupts `minPrice` | **Stripped (`is_decoy: true` + True USD range)** |
| **English Product & Spec Quality** | Raw Chinese Hanzi only | Literal Machine Translation spam | **Clean B2B Industrial English (LLM + Fallback)** |
| **Unique Supplier Shortlist & Safety** | Duplicate listings from same shop | Variable | **`--one-per-supplier` + `--max-budget-usd` Cap** |
| **Effective Cost per 100 Real Factories** *(at 55% 1688 trader ratio)* | `~$1.77` + BYO proxy bill | `~$0.64` (pays for 122 discarded traders) | **`$0.35 flat` (traders skipped pre-billing at `$0`)** |

Full sample dataset: [`benchmarks/verified_1688_factories_sample.csv`](https://github.com/hamzy-hams/1688-sourcing-mcp/blob/main/benchmarks/verified_1688_factories_sample.csv) and [`benchmarks/README.md`](https://github.com/hamzy-hams/1688-sourcing-mcp/blob/main/benchmarks/README.md).

---

## 4 Ways to Use (Pick Your Stack)

### 1. Zero-MCP Agent Skill (Recommended for Claude Code, Codex, Cursor, Windsurf, Antigravity)

Avoid permanent MCP tool-schema token bloat. Install the ~40-token `SKILL.md` that runs `uvx` (or pure `curl` fallback in bare containers) on demand:

```bash
npx skills add hamzy-hams/1688-sourcing-mcp
```

Or in Claude Code Plugin Marketplace (`.claude-plugin/marketplace.json` exposes both `1688-sourcing-skill` Zero-MCP and `1688-sourcing-mcp` HTTP MCP):

```text
/plugin marketplace add hamzy-hams/1688-sourcing-mcp
/plugin install 1688-sourcing-skill@1688-sourcing-mcp
```

### 2. One-Shot CLI (`uvx` or `pip install 1688-sourcing-mcp`)

Pure Python >= 3.10 standard library (`dependencies = []`). Default `--format md` outputs token-compact Markdown tables (~75% fewer tokens than raw JSON); also supports `table`, `json`, `jsonl`, and `--out FILE`:

```bash
export APIFY_TOKEN="apify_api_..."

# Reverse-image factory search from Amazon/Shopify/TikTok photo ($0.0035/match flat, $0 start fee)
uvx --from 1688-sourcing-mcp 1688-sourcing image \
  "https://m.media-amazon.com/images/I/61Cev2aFG5L._AC_SX695_.jpg" \
  --max-per-image 10 --one-per-supplier --province Guangdong --max-budget-usd 0.05

# Direct verified-factory shortlist (1 best offer per unique factory, MOQ <= 300, $0.05 hard cap)
uvx --from 1688-sourcing-mcp 1688-sourcing search "316 stainless steel insulated tumbler" \
  --max 10 --min-score 65 --one-per-supplier --max-moq 300 \
  --province Zhejiang --exclude "lid only,配件" --max-budget-usd 0.05

# Fast wholesale price scan ($0.001/card)
uvx --from 1688-sourcing-mcp 1688-sourcing scan "portable espresso maker" \
  --max 20 --price-min 8 --price-max 35 --format table

# Deep due diligence + image spec OCR on specific 1688 offer URLs or IDs
uvx --from 1688-sourcing-mcp 1688-sourcing audit https://detail.1688.com/offer/741928371923.html
```

Or install permanently:

```bash
pip install 1688-sourcing-mcp
1688-sourcing --help
```

### 3. Ready-to-Import n8n Workflows, OpenAPI 3.1 & Synchronous REST (`curl`, Custom GPTs, Dify.ai, Vertex)

- **Ready-to-Import n8n Workflow JSONs (Zero Custom Nodes Required):**
  - [**`workflows/n8n-amazon-photo-to-1688-factory-sheet.json`**](https://github.com/hamzy-hams/1688-sourcing-mcp/blob/main/workflows/n8n-amazon-photo-to-1688-factory-sheet.json) — Paste any Amazon / Shopify / TikTok product photo URL + target retail USD -> find verified direct 1688 factories & compute landed Sea/Air USD margin.
  - [**`workflows/n8n-weekly-1688-supplier-price-moq-monitor.json`**](https://github.com/hamzy-hams/1688-sourcing-mcp/blob/main/workflows/n8n-weekly-1688-supplier-price-moq-monitor.json) — Automated Monday 08:00 cron monitor alerting when shortlisted 1688 factories raise FOB USD prices, hike MOQ, or drop in Factory Integrity Score (`$0.14/month` for 10 suppliers).
- **1-Click OpenAPI 3.1 Schema Import URL** (for OpenAI Custom GPT Actions, Dify.ai Custom Tools, and Vertex Agent Builder; select **Bearer** auth with your `APIFY_TOKEN`, operation `run1688FactoryIntelligence` or `run1688ReverseImageFactoryFinder`):
  ```text
  https://raw.githubusercontent.com/hamzy-hams/1688-sourcing-mcp/main/openapi.json
  ```
- **Single-Call Synchronous `curl` ( great for n8n `HTTP Request` nodes & scripts):**
  ```bash
  curl -sS -X POST \
    "https://api.apify.com/v2/acts/hamyhams~1688-ai-sourcing-factory-intelligence/run-sync-get-dataset-items?timeout=240&format=json&clean=1" \
    -H "Authorization: Bearer $APIFY_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
      "keywords": ["silicone baby feeding set"],
      "maxItems": 10,
      "includeFullDetails": true,
      "onlyVerifiedManufacturers": true,
      "minIntegrityScore": 65,
      "onePerSupplier": true,
      "maxMoq": 500,
      "maxTotalChargeUsd": 0.05
    }'
  ```

### 4. MCP Server (Claude Desktop, Cursor, Windsurf, VS Code Copilot)

Published on the **Official MCP Registry** as `io.github.hamzy-hams/1688-sourcing-mcp`. Run locally via `uvx` (stdio) or connect via Streamable HTTP (`https://mcp.apify.com/?tools=hamyhams/1688-ai-sourcing-factory-intelligence,hamyhams/1688-reverse-image-factory-finder`):

```json
{
  "mcpServers": {
    "1688-sourcing": {
      "command": "uvx",
      "args": ["1688-sourcing-mcp"],
      "env": {
        "APIFY_TOKEN": "YOUR_APIFY_TOKEN"
      }
    }
  }
}
```

*(Without `uvx`, run `pip install 1688-sourcing-mcp` and set `"command": "1688-sourcing-mcp"`, `"args": []`.)*

You can also inspect the server on [**Glama (`hamzy-hams/1688-sourcing-mcp`)**](https://glama.ai/mcp/servers/hamzy-hams/1688-sourcing-mcp) to browse its tool schemas, check its quality score, or test it online with [Glama MCP Inspector](https://glama.ai/mcp/inspector).

**Hermes Agent (`>=0.23.0`):** A portable, configuration-only Agent Plugins v1 package (no local code, `trust: untrusted`, USD 5/chat spend limit) lives in [`hermes-plugin/`](hermes-plugin/README.md):

```bash
hermes plugins install https://github.com/hamzy-hams/1688-sourcing-mcp#hermes-plugin --no-enable
hermes plugins enable 1688-sourcing
```

---

## Exposed MCP Tools & CLI Mapping

| MCP Tool | CLI Subcommand | Flat Rate | Description |
|---|---|---|---|
| `search_verified_1688_factories` | `1688-sourcing search` | `$0.0035 / factory` | Search 1688 in English/Chinese and return **only verified/likely direct manufacturers** (`min_factory_score=60` default). Supports `one_per_supplier`, `max_moq`, `price_min_usd`, `price_max_usd`, `province`, `city`, `exclude_keywords`, `max_total_charge_usd`. Filtered middlemen = `$0`. |
| `audit_1688_offer_urls` | `1688-sourcing audit` | `$0.0035 / offer` (+ `$0.002` conditional OCR) | Deep-audit specific `detail.1688.com` / `m.1688.com` URLs or offer IDs for 0–100 Factory Integrity Score, SGS/TÜV/Super Factory signals, decoy SKU stripping, and description-image spec charts. |
| `scan_1688_wholesale_prices` | `1688-sourcing scan` | `$0.0010 / card` | Fast bulk search card scan (`max_items=20` default) for rapid USD price discovery and deterministic factory screening. |
| `search_1688_by_image` | `1688-sourcing image` | `$0.0035 / match` | Reverse-image search on 1688.com from Amazon, Shopify, TikTok, or AliExpress product photo URLs (or existing 1688 offer links) with `$0` pre-billing trader & ad filtering, `¥1` decoy SKU stripping, and landed USD freight estimates. |

---

## Development & Unit Tests

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```
