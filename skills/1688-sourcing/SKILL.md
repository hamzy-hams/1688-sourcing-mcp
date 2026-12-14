---
name: 1688-sourcing
description: Search 1688.com by keyword or product photo, verify direct OEM factories vs trading middlemen (0-100 score), strip ¥1 decoy SKUs, and get true USD wholesale tiers + freight estimates via one-shot CLI or curl.
---

# 1688 Factory Verification & Reverse Image Sourcing (Zero-MCP Skill)

Requires `APIFY_TOKEN` in the environment (free $5/month Apify credit covers ~1,400 full factory audits/image matches or 5,000 search cards; get one at `https://console.apify.com/settings/integrations`). Never print or log `$APIFY_TOKEN`.

## When to Pick Each Mode

1. **`scan` ($0.0010 / card)** — Rapid wholesale market price sweep & deterministic factory vs. trader screening across 1688 search cards (`includeFullDetails: false`).
2. **`search` ($0.0035 / factory)** — Keyword search returning direct manufacturer shortlists (`onlyVerifiedManufacturers: true`, `minIntegrityScore: 60` default). Trading middlemen and `--one-per-supplier` duplicates are dropped **before billing ($0)**.
3. **`image` ($0.0035 / match flat)** — Reverse-search 1688.com factories from any product photo URL (Amazon, Shopify, TikTok), local file (`--base64-file`), or existing 1688 offer URL/ID (`--similar-offer`). Zero start/base/hidden detail fees; sponsored ads and trading middlemen are filtered at **$0**.
4. **`audit` ($0.0035 / offer + $0.0020 conditional OCR)** — Deep due diligence on specific `detail.1688.com` / `m.1688.com` URLs or numeric offer IDs.
5. **Budget Cap (`--max-budget-usd` / `maxTotalChargeUsd`)** — Pass `--max-budget-usd 0.05` to enforce hard PPE spend limits.

## Tier 1 Execution: Zero-Dependency CLI (`1688-sourcing` or `uvx`)

Prefer the token-compact Markdown output (`--format md`, default, ~75% fewer tokens than raw JSON):

```bash
# 1) Reverse-image factory search from Amazon/Shopify photo ($0.0035/match flat)
uvx --from 1688-sourcing-mcp 1688-sourcing image "https://m.media-amazon.com/images/I/61Cev2aFG5L._AC_SX695_.jpg" \
  --max-per-image 10 --one-per-supplier --province Guangdong --max-budget-usd 0.05

# 2) Verified direct-factory keyword shortlist (1 best offer per unique factory)
uvx --from 1688-sourcing-mcp 1688-sourcing search "316 stainless steel insulated tumbler" \
  --max 10 --min-score 65 --one-per-supplier --max-moq 300 --max-budget-usd 0.05

# 3) Fast wholesale market price scan ($0.001/card)
uvx --from 1688-sourcing-mcp 1688-sourcing scan "portable espresso maker" \
  --max 20 --price-min 8 --price-max 35 --exclude "case,bag,配件"

# 4) Deep supplier & SKU audit on specific 1688 URLs or offer IDs
uvx --from 1688-sourcing-mcp 1688-sourcing audit https://detail.1688.com/offer/741928371923.html
```

*(If `1688-sourcing` is already installed on `PATH`, run `1688-sourcing ...` directly instead of `uvx --from 1688-sourcing-mcp 1688-sourcing ...`. Add `--format json` or `--out results.json` when structured JSON is needed.)*

## Tier 2 Fallback: Pure `curl` (Containers Without `uvx` / Python)

Always pass `Authorization: Bearer $APIFY_TOKEN` as an HTTP header (never put the token in the URL):

```bash
# Keyword factory search
curl -sS -X POST \
  "https://api.apify.com/v2/acts/hamyhams~1688-ai-sourcing-factory-intelligence/run-sync-get-dataset-items?timeout=240&format=json&clean=1" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"keywords":["stainless steel insulated tumbler"],"maxItems":10,"includeFullDetails":true,"onlyVerifiedManufacturers":true,"minIntegrityScore":65,"onePerSupplier":true,"maxTotalChargeUsd":0.05}'

# Reverse-image factory search
curl -sS -X POST \
  "https://api.apify.com/v2/acts/hamyhams~1688-reverse-image-factory-finder/run-sync-get-dataset-items?timeout=240&format=json&clean=1" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"imageUrls":["https://m.media-amazon.com/images/I/61Cev2aFG5L._AC_SX695_.jpg"],"maxResultsPerImage":10,"onlyVerifiedManufacturers":true,"onePerSupplier":true,"excludeAds":true,"maxTotalChargeUsd":0.05}'
```
