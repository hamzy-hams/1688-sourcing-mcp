# Live 1688 Factory Verification Benchmark Sample (3 FBA Niches)

Generated from 3 live Apify Cloud runs (`Build 0.1.11`, 2026-12-14) of [`hamyhams/1688-ai-sourcing-factory-intelligence`](https://apify.com/hamyhams/1688-ai-sourcing-factory-intelligence).

- **Full Audit Batch:** 78 live 1688 offers audited across 3 Amazon FBA categories (`HtHN2QbCqU3ZWhBLb`, `MaccTi6PDutbeb6m1`, `3UI8hdBTWtoRankQw`) for **$0.2730 buyer PPE equivalent** (`$0.0521` underlying Apify platform usage).
- **On-Category Curated Sample ([`verified_1688_factories_sample.csv`](verified_1688_factories_sample.csv)):** **52 strictly on-category offers** (excluding cross-category search-engine recommendation drift from deep pages): **45 direct/likely manufacturers (86.5%)** vs **7 trading middlemen (13.5%)**, **0% unknown**.

## Category Breakdown (On-Category Curated Sample)

| Category | Apify Run ID | Raw Audited | On-Category | Direct Factories | Trading Middlemen | Factory Median USD | Trader Median USD |
|---|---|---:|---:|---:|---:|---:|---:|
| `stainless steel insulated tumbler` | `HtHN2QbCqU3ZWhBLb` | 24 | 24 | 23 (95.8%) | 1 (4.2%) | $2.47 | $1.49 |
| `portable espresso maker` | `MaccTi6PDutbeb6m1` | 26 | 13 | 12 (92.3%) | 1 (7.7%) | $16.08 | $44.71 |
| `silicone baby feeding set` | `3UI8hdBTWtoRankQw` | 28 | 15 | 10 (66.7%) | 5 (33.3%) | $2.64 | $2.69 |

## Key Takeaways

- **Regional Cluster Density:** `stainless steel insulated tumbler` is heavily concentrated in Yongkang/Wuyi, Zhejiang (**95.8% direct manufacturers** in the sample).
- **Middleman Markup Risk:** In `silicone baby feeding set`, **33.3% of on-category listings** (5/15) were trading companies (`经销批发`), with a higher median unit price than direct manufacturers.
- **Zero-Cost Pre-Billing Filtering:** When running `search_verified_1688_factories` via this MCP server (`onlyVerifiedManufacturers: true`), trading middlemen are discarded **before billing ($0.00)**.
