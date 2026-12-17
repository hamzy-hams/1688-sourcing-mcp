# 1688 Factory Verification & Visual Sourcing for Hermes Agent

Source direct 1688.com OEM factories from English keywords, 1688 URLs, or product photos (Amazon, Shopify, TikTok) directly inside Hermes Agent—without 1688 login cookies or Chinese proxy setup.

This is a configuration-only Agent Plugins v1 package (`plugin.json`, `mcp.json`, and `skills/1688-factory-sourcing/SKILL.md`) with **no local code**. It connects Hermes to Apify's hosted MCP server limited to two Actors published by Hamas A. Rahman (Apify user `hamyhams`), the author of this plugin:

- **`hamyhams/1688-ai-sourcing-factory-intelligence`** — Keyword factory search, fast wholesale price scan, and deep 1688 URL/offer ID audits with deterministic `0–100` manufacturer vs. trading-company (`经销批发`) scoring, `¥1` bait SKU stripping, B2B English normalization, and landed sea/air freight estimates.
- **`hamyhams/1688-reverse-image-factory-finder`** — Reverse-image factory matching from any public product photo URL (Amazon, Shopify, TikTok) or existing 1688 offer ID, with ads and trading middlemen pre-filtered before billing.

Hamas A. Rahman (`hamyhams` on Apify) is paid for each billed Actor event returned. Every run executes in and bills your own Apify account. Free Apify accounts include **USD 5.00/month** in platform usage credit (enough for ~1,400 verified factory audits or visual matches per month).

## Install in Hermes Agent

Requires Hermes Agent `>=0.23.0`.

```bash
hermes plugins install 1688-sourcing --no-enable
hermes plugins enable 1688-sourcing
```

Or directly from this repository subdirectory:

```bash
hermes plugins install https://github.com/hamzy-hams/1688-sourcing-mcp#hermes-plugin --no-enable
hermes plugins enable 1688-sourcing
```

### Connect Your Apify Account (OAuth)

Apify's hosted MCP server requires OAuth, which a portable `mcp.json` cannot declare directly. In your Hermes configuration (`~/.hermes/config.yaml`), include the following server block under `mcp_servers:`:

```yaml
mcp_servers:
  1688-sourcing-apify:
    url: "https://mcp.apify.com/?tools=hamyhams/1688-ai-sourcing-factory-intelligence,hamyhams/1688-reverse-image-factory-finder"
    auth: oauth
    trust: untrusted
```

Then run the browser sign-in flow in an interactive terminal and start a new session (or run `/reload-mcp`):

```bash
hermes mcp login 1688-sourcing-apify
```

Keep `trust: untrusted` in that block. On Hermes `0.23`, a user `config.yaml` entry replaces the package's own settings for that server; leaving `trust: untrusted` ensures Hermes asks for approval before every paid call. On Hermes `1.0.0+`, omitting `trust` preserves the package's `untrusted` default.

Because the server is marked `untrusted`, Hermes prompts before every tool call, enforces a **USD 5.00 per-chat spend limit**, and refuses calls during unattended/cron runs unless you explicitly switch `trust` to `full` in your own server block.

## Pricing (Pay-Per-Event on Your Apify Account)

| Tool / Mode | Rate (USD) | Notes |
|---|---|---|
| `hamyhams--1688-ai-sourcing-factory-intelligence` (fast scan, `includeFullDetails: false`) | USD 0.0010 / card | Wholesale price sweep & deterministic factory/trader tag |
| `hamyhams--1688-ai-sourcing-factory-intelligence` (verified factory / URL audit) | USD 0.0035 / offer | Trading middlemen (`经销批发`) & duplicate suppliers filtered at USD 0 |
| Optional image-embedded spec OCR (`extractImageSpecs: true`) | + USD 0.0020 / offer | Only charged when explicitly enabled |
| `hamyhams--1688-reverse-image-factory-finder` | USD 0.0035 / match | Flat rate; sponsored ads & trading middlemen filtered at USD 0 |
| Actor start fee | USD 0.00 | No base or startup charge |

The skill passes `maxTotalChargeUsd` (default USD 0.05–0.10) on standard lookups and asks before any run estimated above USD 1.00.

## What It Sends Where (Disclosure)

- **Configuration only, no local code:** This package contains only JSON manifests and Markdown skill instructions. It runs no local Python/JS/shell scripts, starts no background processes, stores no credentials, and sends no telemetry.
- **Remote MCP server:** Every tool call goes to Apify's hosted MCP server (`https://mcp.apify.com`) and runs the selected Actor in your own Apify account. Only the search inputs you provide (keywords, 1688 URLs/offer IDs, or public product image URLs, plus filter parameters) are sent to Apify.
- **Public 1688 pages only:** Both Actors read public 1688.com product/supplier pages and never sign in to a 1688 account. Output datasets stay in your own Apify account under Apify's retention and privacy policy (`https://apify.com/privacy-policy`).
- **Dynamic remote tools:** The MCP tool definitions are served by `mcp.apify.com` at runtime and are not covered by the pinned git commit SHA.
- **Independence:** Independent sourcing tool; not affiliated with 1688.com or Alibaba Group.

## License

MIT — see [LICENSE](LICENSE).
