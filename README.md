# `1688-sourcing-mcp` — 1688 Factory Verification & True USD Sourcing MCP Server

[![mcptry status & score](https://mcptry.com/badge/io.github.hamzy-hams/1688-sourcing-mcp.svg)](https://mcptry.com/servers/io.github.hamzy-hams/1688-sourcing-mcp)
[![Official MCP Registry](https://img.shields.io/badge/MCP_Registry-io.github.hamzy--hams%2F1688--sourcing--mcp-blue)](https://registry.modelcontextprotocol.io)

Zero-dependency Python Model Context Protocol (MCP) server wrapping the live Apify Actor [**1688 Scraper & Factory Verifier (`hamyhams/1688-ai-sourcing-factory-intelligence`)**](https://apify.com/hamyhams/1688-ai-sourcing-factory-intelligence).

Give Claude Desktop, Cursor, Windsurf, or any stdio MCP agent direct access to Chinese factory intelligence—without 1688 login cookies, Chinese proxy setup, or raw Hanzi JSON dumps.

## Why Use This MCP Server?

- **Zero External Dependencies:** Pure Python >= 3.11 standard library (`json`, `urllib.request`, `sys.stdin/stdout`). Runs cleanly via `python3 -m sourcing_1688_mcp.server` or `uvx` without dependency conflicts.
- **Skips 30%-Markup Middlemen at $0:** Filters out 1688 trading companies (`经销批发`) before billing and scores real factories (`0–100 Factory Integrity Score`).
- **Strips ¥1 & Accessory Bait SKUs:** Removes `¥0.01` deposit links and cheap spare-part SKUs so your agent quotes real wholesale USD tiers + estimated air/sea freight.
- **Fits Inside Apify's Free $5 Monthly Credit:** Every Apify Free account includes **$5.00/month** in platform usage—enough for **~1,400 full factory audits** (`$0.0035/offer`) or **5,000 wholesale search cards** (`$0.001/card`).
  - Get your free API token: [Apify Console -> Settings -> Integrations](https://console.apify.com/settings/integrations)
  - Actor Store page: [apify.com/hamyhams/1688-ai-sourcing-factory-intelligence](https://apify.com/hamyhams/1688-ai-sourcing-factory-intelligence)

---

## Exposed MCP Tools

| Tool Name | Default Cost | Purpose |
|---|---|---|
| `search_verified_1688_factories` | `$0.0035 / factory` | Search 1688 in English or Chinese and return **only verified/likely direct manufacturers** (`min_factory_score=60` default, `max_items=10`). Filtered middlemen cost `$0`. |
| `audit_1688_offer_urls` | `$0.0035 / offer` (+ `$0.002` if OCR specs extracted) | Audit specific `detail.1688.com` / `m.1688.com` URLs or offer IDs for factory authenticity, decoy SKUs, B2B English specs, and embedded description image spec charts (`extract_image_specs=True`). |
| `scan_1688_wholesale_prices` | `$0.0010 / card` | Fast bulk search card scan (`max_items=20` default) for rapid wholesale price discovery and factory screening. |

---

## Installation & Configuration

### Option A: Run Directly From Local Clone (Zero `pip install` Needed)

```bash
git clone https://github.com/hamzy-hams/1688-sourcing-mcp.git 1688-sourcing-mcp
```

#### Claude Desktop (`claude_desktop_config.json`)

```json
{
  "mcpServers": {
    "1688-sourcing": {
      "command": "python3",
      "args": ["/absolute/path/to/1688-sourcing-mcp/src/sourcing_1688_mcp/server.py"],
      "env": {
        "APIFY_TOKEN": "YOUR_APIFY_TOKEN"
      }
    }
  }
}
```

#### Cursor / Windsurf (`.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "1688-sourcing": {
      "command": "python3",
      "args": ["/absolute/path/to/1688-sourcing-mcp/src/sourcing_1688_mcp/server.py"],
      "env": {
        "APIFY_TOKEN": "YOUR_APIFY_TOKEN"
      }
    }
  }
}
```

### Option B: Editable Package Install

```bash
pip install -e .
```

Then set `"command": "1688-sourcing-mcp"` with `"args": []` in your MCP client config.

---

## Example Agent Prompts

1. **Direct Factory Discovery (Amazon FBA):**
   > *"Use `search_verified_1688_factories` to find 8 direct Chinese factories making stainless steel insulated tumblers with `min_factory_score` 65. Build a comparison table with English factory name, score, MOQ, true USD min/max price, and sea freight per unit."*
2. **Supplier Due Diligence Before Deposit:**
   > *"Audit `https://detail.1688.com/offer/642701022199.html` with `audit_1688_offer_urls`. Check whether they are a real manufacturer or a trading company, list any ¥1 decoy SKUs stripped, and extract carton specs from the description images."*
3. **Fast Market Price Sweep:**
   > *"Run `scan_1688_wholesale_prices` on `portable espresso maker` (`max_items=25`) to estimate median wholesale USD pricing across 1688 suppliers."*

---

## Live Benchmark Sample

See [`benchmarks/verified_1688_factories_sample.csv`](benchmarks/verified_1688_factories_sample.csv) and [`benchmarks/README.md`](benchmarks/README.md) for a curated on-category sample from 3 live Apify Cloud FBA sourcing audits (factory integrity scores, direct-manufacturer vs. trader split, true wholesale USD prices, MOQs, and sea freight estimates).

---

## Running Unit Tests

```bash
python3 -m unittest discover -s tests -v
```
