# Ready-to-Import n8n Workflows (`1688-sourcing`)

Copy-paste (`Ctrl+C` / `Ctrl+V`) or **Import from File / URL** directly onto your n8n canvas. Both templates require **zero custom community nodes** (100% built-in n8n `HTTP Request`, `Set`, `Code`, `Schedule`, and `IF` nodes) and run well inside Apify's **free $5.00/month** credit tier.

## 1. [`n8n-amazon-photo-to-1688-factory-sheet.json`](n8n-amazon-photo-to-1688-factory-sheet.json)
**Use Case:** Drop any Amazon, Shopify, TikTok, or AliExpress product image URL + target retail USD price -> uncover verified direct China manufacturers on 1688.com -> calculate landed Sea/Air USD cost & net gross margin after marketplace referral fees.
- **Powered by:** [`hamyhams/1688-reverse-image-factory-finder`](https://apify.com/hamyhams/1688-reverse-image-factory-finder) (`$0.0035` per delivered factory match; trading middlemen, sponsored ads, and `¥1` decoy SKUs dropped pre-billing at `$0`).
- **Output Columns:** `factory_score` (0–100), `classification`, `factory_name_en`, `location_en`, `product_title_en`, `moq`, `fob_min_usd`, `sea_freight_usd`, `landed_sea_cost_usd`, `est_profit_per_unit_usd`, `est_margin_after_15pct_fee`, `offer_url`.

## 2. [`n8n-weekly-1688-supplier-price-moq-monitor.json`](n8n-weekly-1688-supplier-price-moq-monitor.json)
**Use Case:** Automated Monday 08:00 cron monitor for your shortlisted 1688 supplier URLs. Audits true wholesale USD tiers (after stripping `¥1` bait SKUs), MOQ changes, and Factory Integrity Score drift, routing anomalies (`has_alert: true`) straight to Slack, Telegram, Email, or Google Sheets.
- **Powered by:** [`hamyhams/1688-ai-sourcing-factory-intelligence`](https://apify.com/hamyhams/1688-ai-sourcing-factory-intelligence) (`$0.0035` per audited supplier URL — monitoring 10 factories every week costs **`$0.14/month`**).

## Quick Setup (60 Seconds)
1. Grab your free Apify API token at **[Apify Console -> Settings -> Integrations](https://console.apify.com/settings/integrations)**.
2. In n8n, open the Apify **HTTP Request** node -> **Authentication: Generic Credential Type** -> **Header Auth** -> create credential:
   - **Name:** `Authorization`
   - **Value:** `Bearer apify_api_YOUR_TOKEN`
3. Click **Test workflow** (or toggle **Active** on the weekly monitor).
