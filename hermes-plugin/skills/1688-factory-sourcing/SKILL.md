---
name: 1688-factory-sourcing
description: Source and verify direct 1688.com OEM factories from English keywords, 1688 URLs, or product photos (Amazon, Shopify, TikTok) via Apify hosted MCP Actors published by Hamas A. Rahman (hamyhams), billed per result to the user's own Apify account.
---

# 1688 Factory Verification & Visual Sourcing

This skill uses the `1688-sourcing-apify` remote MCP server (`https://mcp.apify.com/?tools=hamyhams/1688-ai-sourcing-factory-intelligence,hamyhams/1688-reverse-image-factory-finder`). Both Apify Actors are published by Hamas A. Rahman (Apify user `hamyhams`), the author of this plugin, who is paid for each billed result event. Every call executes in and bills the user's own Apify account (free Apify accounts include USD 5.00/month platform credit).

## Choosing the Right Tool & Mode

1. **Reverse-Image Factory Search (`hamyhams--1688-reverse-image-factory-finder`) — USD 0.0035 flat per visual factory match:**
   - Use when the user supplies a product photo URL (`imageUrls`, e.g., Amazon, Shopify, TikTok, or Alibaba product image) or an existing 1688 offer URL/ID (`similarToOffers`) to find visually matching factories.
   - Recommended defaults: `maxResultsPerImage: 10`, `onlyVerifiedManufacturers: true`, `onePerSupplier: true`, `excludeAds: true`, `maxTotalChargeUsd: 0.05`.
   - Optional filters: `minSimilarity`, `priceMin`, `priceMax`, `provinces`.
   - Sponsored ads and trading middlemen are filtered before billing (USD 0).

2. **Verified Factory Keyword Search (`hamyhams--1688-ai-sourcing-factory-intelligence`) — USD 0.0035 per verified factory offer:**
   - Use when the user wants a vetted shortlist of direct Chinese manufacturers from English or Chinese keywords (`keywords`).
   - Recommended defaults: `maxItems: 10`, `includeFullDetails: true`, `onlyVerifiedManufacturers: true`, `minIntegrityScore: 60`, `onePerSupplier: true`, `maxTotalChargeUsd: 0.05`.
   - Optional filters: `priceMin`, `priceMax`, `maxMoq`, `province`, `city`, `excludeKeywords`.
   - Trading companies (`经销批发`) and duplicate shop offers are dropped before billing (USD 0).

3. **Fast Wholesale Price Scan (`hamyhams--1688-ai-sourcing-factory-intelligence`) — USD 0.0010 per search card:**
   - Use when the user only needs a broad market price sweep without full supplier detail audits.
   - Set `includeFullDetails: false`, `maxItems: 20`, and `maxTotalChargeUsd: 0.05`.

4. **Specific 1688 Offer Audit (`hamyhams--1688-ai-sourcing-factory-intelligence`) — USD 0.0035 per offer (+ USD 0.0020 optional image OCR):**
   - Use when the user provides specific `detail.1688.com` / `m.1688.com` URLs or numeric offer IDs via `offerUrlsOrIds`.
   - Set `extractImageSpecs: true` only when the user explicitly asks to OCR specs embedded in product description images.

## Cost Guardrails & Execution Flow

1. **Cap spend on every call.** Always pass `maxTotalChargeUsd` (typically `0.05` to `0.10` for standard shortlists) alongside `maxItems` or `maxResultsPerImage`. If an estimated run would exceed USD 1.00, state the estimated cost in one line and wait for the user's explicit confirmation before running.
2. **Wait for completion.** If an Actor tool returns a run with status `READY` or `RUNNING`, call `get-actor-run` with the `runId` and `waitSecs: 45` until it reaches `SUCCEEDED`, `FAILED`, `ABORTED`, or `TIMED-OUT`. Never summarize an unfinished run as complete.
3. **Read items and run summary.** Fetch structured results with `get-dataset-items` (using the run's `defaultDatasetId`) and inspect `RUN_SUMMARY` via `get-key-value-store-record` (using `defaultKeyValueStoreId`) when fewer items than requested are returned.

## Output Format

1. **Supplier Table:** Supplier Name (EN/ZH), Province/City, Integrity Score (`0-100`) & Role (`verified_manufacturer` / `likely_manufacturer`), True Wholesale USD Tier(s), MOQ, OEM/ODM Signal, Est. Landed Sea Freight, and 1688 Offer Link.
2. **Data Caveats:** Note that `¥1` deposit and spare-part bait SKUs are stripped where detected, sea/air freight figures are estimates only (excluding customs duties, import tariffs, and inspection fees), and factory verification scores come from public 1688 listing/business-model signals—users must still order samples and verify certifications directly before placing bulk orders.
3. **Cost Line:** End with one line estimated from the pricing table:
   `Apify cost: about USD X for N results, billed to your Apify account.`

## Error Handling

- **Unauthorized / Missing Tools:** If `1688-sourcing-apify` returns an authentication error or its tools are unavailable, instruct the user to sign in to Apify via `hermes mcp login 1688-sourcing-apify` (after configuring the OAuth entry in Hermes `config.yaml` as shown in the plugin README) and retry.
- **Zero or Partial Results:** Inspect `RUN_SUMMARY` (`FILTERED_TRADERS`, `NO_RESULTS`, `BUDGET_CAP_REACHED`, or `UPSTREAM_BLOCKED`). Suggest relaxing `minIntegrityScore`, removing `province`/`maxMoq` filters, or switching between keyword search and reverse-image search. Unreturned or pre-filtered offers are not billed.
