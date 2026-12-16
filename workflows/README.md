# Ready-to-Import n8n Workflows (`1688-sourcing`)

Copy-paste (`Ctrl+C` / `Ctrl+V`) or **Import from File / URL** directly onto your n8n canvas. Both templates require **zero custom community nodes** (100% built-in n8n `HTTP Request`, `Set`, `Code`, `Schedule`, and `IF` nodes) and run well inside Apify's **free $5.00/month** credit tier.

## 1. [`n8n-amazon-photo-to-1688-factory-sheet.json`](n8n-amazon-photo-to-1688-factory-sheet.json)
**Use Case:** Two-stage sourcing pipeline with shareable **n8n Form** + 1-click sample trigger. Drop any Amazon, Shopify, TikTok, or AliExpress product image URL + target retail USD price -> discover verified direct China manufacturers on 1688.com -> filter profitable candidates & batch-audit the **Top 3** finalists for true wholesale USD tiers (stripping `¥1` bait SKUs) -> upsert deduplicated rows (`offer_id`) to **Google Sheets** and export a downloadable **CSV** scorecard in parallel.
- **Powered by:** [`hamyhams/1688-reverse-image-factory-finder`](https://apify.com/hamyhams/1688-reverse-image-factory-finder) (Stage 1 visual discovery) + [`hamyhams/1688-ai-sourcing-factory-intelligence`](https://apify.com/hamyhams/1688-ai-sourcing-factory-intelligence) (Stage 2 deep SKU & tier audit; trading middlemen, sponsored ads, and `¥1` decoy SKUs dropped pre-billing).
- **Output Columns:** `sourcing_verdict`, `offer_id`, `match_rank`, `similarity_score`, `factory_score` (0–100), `classification`, `factory_name_en`, `location_en`, `product_title_en`, `moq`, `fob_min_usd`, `fob_max_usd`, `price_tiers_usd`, `valid_sku_count`, `decoy_skus_stripped`, `sea_freight_usd`, `landed_sea_cost_usd`, `landed_air_cost_usd`, `est_profit_per_unit_usd`, `est_margin_after_15pct_fee`, `verification_signals`, `risk_flags`, `offer_url`.

## 2. [`n8n-weekly-1688-supplier-price-moq-monitor.json`](n8n-weekly-1688-supplier-price-moq-monitor.json)
**Use Case:** Automated Monday 08:00 cron monitor for your shortlisted 1688 supplier URLs. Audits true wholesale USD tiers (after stripping `¥1` bait SKUs), MOQ changes, and Factory Integrity Score drift, routing anomalies (`has_alert: true`) straight to Slack, Telegram, Email, or Google Sheets.
- **Powered by:** [`hamyhams/1688-ai-sourcing-factory-intelligence`](https://apify.com/hamyhams/1688-ai-sourcing-factory-intelligence) (`$0.0035` per audited supplier URL — monitoring 10 factories every week costs **`$0.14/month`**).

## Quick Setup (60 Seconds)
1. Grab your free Apify API token at **[Apify Console -> Settings -> Integrations](https://console.apify.com/settings/integrations)**.
2. In n8n, open the Apify **HTTP Request** node -> **Authentication: Generic Credential Type** -> **Header Auth** -> create credential:
   - **Name:** `Authorization`
   - **Value:** `Bearer apify_api_YOUR_TOKEN`
3. Click **Test workflow** (or toggle **Active** on the weekly monitor).
