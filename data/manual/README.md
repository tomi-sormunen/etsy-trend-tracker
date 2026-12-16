# Manual weekly inputs

Put one CSV per week here, named after the Monday that starts the week, e.g. `2026-11-30.csv`.
Enable it with `"manual_csv"` in `config.toml` → `[sources] enabled` (on by default).

Columns: `keyword`, `category`, then any of these (blank cells are skipped):

| column | meaning |
|---|---|
| `demand` | relative search demand, 0–100 (scale your numbers so the most-searched keyword ≈ 100) |
| `demand_growth_wow_pct` | week-over-week % change in searches |
| `supply` | number of active Etsy listings (the result count Etsy shows for the search) |
| `buying` | any buying signal you track (e.g. sales of your own listings for that keyword) |
| `median_price` | typical price |

Good places to get these numbers by hand:
- **Etsy Marketplace Insights** (Shop Manager → Marketing): real Etsy search data. A free shop gets a limited number of lookups each week.
- **eRank / EverBee / Marmalead**: paid tools with their own estimates. Use them for comparing keywords with each other, not as exact counts.

Example:

```csv
keyword,category,demand,demand_growth_wow_pct,supply
crochet top,Clothing & accessories,72,8,29800
wavy mirror,Home decor,,-12,114000
```
