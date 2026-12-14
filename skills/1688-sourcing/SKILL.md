---
name: 1688-sourcing
description: Search 1688.com in English/Chinese, verify direct OEM factories vs trading middlemen (0-100 score), strip ¥1 decoy SKUs, and get true USD wholesale tiers + freight estimates via one-shot CLI or curl.
---

# 1688 Factory Verification & True USD Sourcing (Zero-MCP Skill)

Requires `APIFY_TOKEN` in the environment (free $5/month Apify credit covers ~1,400 full factory audits or 5,000 search cards; get one at `https://console.apify.com/settings/integrations`). Never print or log `$APIFY_TOKEN`.

## When to Pick Each Mode

1. **`scan` ($0.0010 / card)** — Rapid wholesale market price sweep & deterministic factory vs. trader screening across 1688 search cards (`includeFullDetails: false`). Run first when exploring broad categories.
2. **`search` ($0.0035 / factory)** — Direct manufacturer shortlist (`onlyVerifiedManufacturers: true`, `minIntegrityScore: 60` default). Trading middlemen (`经销批发`) and duplicate shops (`--one-per-supplier`) are discarded **before billing ($0)**. Strips `¥1` / spare-part bait SKUs, normalizes B2B English specs, and estimates air/sea freight per unit.
3. **`audit` ($0.0035 / offer + $0.0020 conditional OCR)** — Deep due diligence on specific `detail.1688.com` / `m.1688.com` URLs or numeric offer IDs, including description-image spec table OCR.
4. **Budget Cap (`--max-budget-usd` / `maxTotalChargeUsd`)** — Pass `--max-budget-usd 0.05` (or user-specified cap) to guarantee hard PPE spend limits on exploratory runs.

## Tier 1 Execution: Zero-Dependency CLI (`1688-sourcing` or `uvx`)

Prefer the token-compact Markdown output (`--format md`, default, ~75% fewer tokens than raw JSON):

```bash
# 1) Verified direct-factory shortlist (1 best offer per unique factory)
uvx --from 1688-sourcing-mcp 1688-sourcing search "316 stainless steel insulated tumbler" \
  --max 10 --min-score 65 --one-per-supplier --max-moq 300 --max-budget-usd 0.05

# 2) Fast wholesale market price scan ($0.001/card)
uvx --from 1688-sourcing-mcp 1688-sourcing scan "portable espresso maker" \
  --max 20 --price-min 8 --price-max 35 --exclude "case,bag,配件"

# 3) Deep supplier & SKU audit on specific 1688 URLs or offer IDs
uvx --from 1688-sourcing-mcp 1688-sourcing audit https://detail.1688.com/offer/741928371923.html
```

*(If `1688-sourcing` is already installed on `PATH`, run `1688-sourcing ...` directly instead of `uvx --from 1688-sourcing-mcp 1688-sourcing ...`. Add `--format json` or `--out results.json` when structured JSON is needed.)*

## Tier 2 Fallback: Pure `curl` (Containers Without `uvx` / Python)

Always pass `Authorization: Bearer $APIFY_TOKEN` as an HTTP header (never put the token in the URL):

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/hamyhams~1688-ai-sourcing-factory-intelligence/run-sync-get-dataset-items?timeout=240&format=json&clean=1" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "keywords": ["stainless steel insulated tumbler"],
    "maxItems": 10,
    "includeFullDetails": true,
    "aiNormalizeEnglish": true,
    "onlyVerifiedManufacturers": true,
    "minIntegrityScore": 65,
    "onePerSupplier": true,
    "maxMoq": 300,
    "maxTotalChargeUsd": 0.05
  }'
```
