# Etsy Trend Tracker

A small weekly pipeline that answers three questions every Monday morning:

1. **What are people searching for most?** (past week)
2. **What are people buying most?** (past week, through the best signal you're allowed to use)
3. **Where is the biggest gap between demand and supply?** (offering gaps: searched a lot, offered little)

It collects signals from data sources you're allowed to use, stores a weekly history in git, and publishes a static dashboard. The dashboard shows top keywords, biggest gainers and drops, offering gaps, categories, new keywords and trends over time.

![Dashboard with demo data](docs/dashboard-demo.png)
*Screenshot generated from synthetic demo data (`python -m etsy_trends demo`).*

---

## The data problem (read this first)

Research turned up one constraint that shapes the whole design:

- **Etsy publishes no search-volume or sales data.** Every third-party "Etsy search volume" or "sales estimate" (eRank, EverBee, Marmalead…) is a model built from indirect signals. eRank's own help pages say it relies on third-party data companies for search-volume estimates. Reviewers report sizeable errors in sales estimates, so use these figures to compare keywords with each other, not as exact counts.
- **The official Etsy Open API v3 has the raw material.** For any keyword it gives active listing counts, prices, tags and `num_favorers`. But Etsy's **API Terms (updated 16 June 2025)** say you may not use the API *"to collect, scan, or otherwise request Etsy content for purposes of analytics … unless expressly authorised in writing by Etsy."* This tool is analytics, so the Etsy collector **refuses to run until you've confirmed you have that written authorisation** (`authorized_by_etsy = true`).
- **Scraping etsy.com is not an option.** The same terms forbid automated scraping. The site also sits behind DataDome bot protection, which blocks plain HTTP clients and most headless browsers. The many Apify "Etsy keyword/trend scraper" actors work this way, and this project deliberately doesn't use them.
- Since **9 Feb 2026**, every Etsy API call needs `x-api-key: <keystring>:<shared_secret>`, not the keystring alone.

So the tracker is built around **pluggable sources**: some you can use today, and some you can switch on once you have access.

## Data sources

| Source | Gives | Access | Status in this repo |
|---|---|---|---|
| **Pinterest Trends API** (`/v5/trends/keywords/{region}/top/{monthly\|growing}`) | Top searched keywords, 0–100 relative volume, week-over-week / month-over-month / year-over-year growth, by interest (home decor, DIY & crafts, wedding, …) | Free Pinterest developer app, OAuth token with `user_accounts:read` | ✅ `pinterest` collector, **on by default**. Pinterest is a widely used leading indicator for gift, decor and handmade demand. |
| **Manual weekly CSV** | Anything you look up yourself: **Etsy Marketplace Insights** (real Etsy search data, a limited number of free lookups per week), Etsy result counts, eRank exports | None | ✅ `manual_csv` collector, **on by default**. See [`data/manual/README.md`](data/manual/README.md). |
| **Etsy Open API v3** (`findAllListingsActive`) | Supply (active listings per keyword), median price, buying proxy (favourites gained per week on the top 100 listings) | Etsy app (keystring + shared secret) **and Etsy's written authorisation for analytics** | ✅ `etsy_api` collector, **off** until `authorized_by_etsy = true` |
| Google Trends | Search interest; `gprop=froogle` gives Shopping intent | Official API is **alpha, by application only**. `pytrends` was archived in April 2025, and its trending-search methods now return 404. | ❌ Not implemented. Add it once you have alpha access. |
| Etsy autocomplete / Trending page | Rank of suggested searches | Undocumented internal endpoint, scraping | ❌ Excluded (Terms of Use) |
| Paid tools (eRank, EverBee, Marmalead) | Estimated Etsy search volume, competition, sales | Subscription; no general public API | ➖ Feed their numbers in through the manual CSV |

### What "buying" means here

No legitimate source exposes other shops' sales. The tracker uses **favourite velocity**: favourites gained in a week on a keyword's top 100 listings (via the Etsy API, once authorised). Favourites are a strong purchase-intent signal and are the only per-listing engagement number the API returns. You can also supply your own `buying` numbers (e.g. sales of your own listings) in the manual CSV.

## How it works

```
 config.toml (seed keywords, sources)
        │
        ▼
 ┌──────────────┐   discovered keywords are passed on   ┌──────────────┐
 │  pinterest   │ ─────────────────────────────────────► │   etsy_api   │ … (collectors run in order)
 └──────────────┘                                        └──────────────┘
        │ Observation(week, source, keyword, category, metric, value)
        ▼
 data/observations.csv   ← long-format history, committed to git every week
        │
        ▼
 analysis.py  → top searched, top buying, gainers/drops, gaps, categories, new entrants, history
        │
        ▼
 site/index.html  (single static page, Chart.js)  → GitHub Pages
```

Every collector maps its data onto five canonical metrics, so the analysis code doesn't care where a number came from:

| metric | meaning |
|---|---|
| `demand` | relative search volume, 0–100, comparable across keywords within a source and week |
| `demand_growth_wow_pct` | week-over-week % change in searches, as reported by the source |
| `supply` | number of active Etsy listings for the keyword |
| `buying` | buying-interest proxy (favourites gained per week) |
| `median_price` | median price of the keyword's top listings |

When several sources report the same metric for a keyword, the analysis averages them.
**Gap score** = demand percentile − supply percentile, ranging from −1 to 1. It is high when a keyword is searched more than most but has fewer listings than most.

## Quick start

```bash
pip install -e ".[dev]"
```

See the dashboard right away with synthetic data (writes to `data/demo/` and `site-demo/`, never touching real data):

```bash
python -m etsy_trends demo
```

Then open `site-demo/index.html` in a browser.

Run the tests:

```bash
pytest -q
```

### Commands

| command | does |
|---|---|
| `python -m etsy_trends collect [--week YYYY-MM-DD]` | fetches one week from the enabled sources into `data/observations.csv` (default: the last completed Monday–Sunday week) |
| `python -m etsy_trends build [--week …]` | renders `site/index.html` and `site/report.json` from stored data |
| `python -m etsy_trends run` | `collect` followed by `build`; this is what the weekly workflow runs |
| `python -m etsy_trends demo [--weeks 26]` | synthetic history and dashboard for exploring the UI |

## Setting up real data

### 1. Pinterest (recommended first source)

1. Create an app at developers.pinterest.com (free) and generate an access token with the `user_accounts:read` scope.
2. Set the token locally, then run the pipeline:

```bash
export PINTEREST_ACCESS_TOKEN=...
```

```bash
python -m etsy_trends run
```

3. Adjust `region` and `interests` under `[sources.pinterest]` in `config.toml`.

### 2. Manual Marketplace Insights numbers (optional)

Each week, look up your keywords in Etsy's Marketplace Insights tool and save them as `data/manual/<monday>.csv`. The format is in [`data/manual/README.md`](data/manual/README.md).

### 3. Etsy API (once authorised)

1. Register an app at etsy.com/developers to get a keystring and shared secret. New apps wait for Etsy's approval.
2. **Ask Etsy for written authorisation** to use the API for market analytics. Without it, this use breaks the API Terms.
3. Then set `authorized_by_etsy = true` and add `"etsy_api"` to `enabled`, after `"pinterest"`. Set the credentials:

```bash
export ETSY_API_KEYSTRING=... ETSY_SHARED_SECRET=...
```

The collector makes one call per keyword (about 4 per second). The buying proxy appears from the second weekly run onward, because it needs last week's favourites snapshot (`data/state/etsy_favorites.json`).

### 4. Weekly automation (GitHub Actions + Pages)

`.github/workflows/weekly.yml` runs every **Monday at 05:17 UTC** (and on demand from the Actions tab). It:
1. collects the week that just ended and rebuilds the dashboard,
2. commits the updated `data/` history back to the repository,
3. publishes `site/` to GitHub Pages.

To enable it:
- Merge to the default branch. Scheduled workflows only run from the default branch.
- **Settings → Pages → Source: GitHub Actions**.
- **Settings → Secrets and variables → Actions**: add `PINTEREST_ACCESS_TOKEN`, plus `ETSY_API_KEYSTRING` and `ETSY_SHARED_SECRET` if you use the Etsy source.

A run fails loudly (and Pages isn't updated) if an enabled source is missing its credentials or an API call fails.

## Project layout

```
etsy_trends/
  models.py            Observation + canonical metric names + week helpers
  config.py            config.toml loader
  store.py             CSV history (upsert by week/source/keyword/metric)
  collectors/
    pinterest.py       Pinterest Trends API
    etsy_api.py        Etsy Open API v3 (gated on written authorisation)
    manual_csv.py      hand-entered weekly numbers
    demo.py            synthetic data for `demo`
  analysis.py          weekly report: rankings, movers, gaps, history
  dashboard.py         embeds the report into templates/dashboard.html
  cli.py               collect / build / run / demo
tests/                 pytest suite (HTTP faked; no network needed)
data/observations.csv  the history (created by the first run)
```

## Ideas for what else it could surface

These came up while researching how sellers and existing tools approach trend-spotting:

- **Seasonality calendar.** Pinterest's `seasonal` trend type and its 90-day `predicted_time_series` show what will peak in the next 4–12 weeks: the lead time you need to make and list a product.
- **Saturation speed.** Track how fast `supply` grows for a rising keyword. A gap that closes in three weeks is a different opportunity from one that stays open.
- **Price-band gaps.** Demand vs. supply within price bands, e.g. "lots of $60+ listings, few under $20".
- **Tag mining.** Tags co-occurring on the top listings for a rising keyword suggest long-tail variants to target (Etsy API `tags` field).
- **Digital vs. physical split.** Digital downloads (templates, planners, SVGs) can be produced quickly, so a gap there is especially actionable (`listing_type`).
- **Weekly digest.** Email or Slack summary of the top five gaps and gainers, optionally with an LLM-written note and product ideas.
- **Pinterest product-category trends** (`/v5/trends/product_categories/trending`) for a category-level shopping view.
- **Google Trends** with Shopping intent once the official API opens up.

## Limitations

- Pinterest demand reflects Pinterest users, not Etsy searches. It is a strong leading indicator, but a proxy. Its 0–100 values are scaled within each week's response, so compare keywords *within* a week. The week-over-week growth figures (reported by Pinterest from actual volumes) are what make the movers chart.
- The buying proxy needs the Etsy API, and that needs Etsy's written authorisation.
- Without the Etsy API or manual `supply` numbers there is no supply data, so the offering-gaps view stays empty.

## Research notes

- Etsy API Terms (analytics and scraping clauses, 16 June 2025): https://www.etsy.com/legal/api
- Etsy shared-secret requirement from 9 Feb 2026: https://github.com/etsy/open-api/discussions/1529
- Pinterest Trends API: https://developers.pinterest.com/docs/analytics-and-reports/trends/ (OpenAPI spec: https://github.com/pinterest/api-description)
- Google Trends API alpha: https://developers.google.com/search/apis/trends
- pytrends archived (April 2025): https://dev.to/esteban_ortega/pytrends-is-dead-heres-how-to-get-google-trends-data-in-2026-1a18
- Etsy Marketplace Insights: https://help.etsy.com/hc/en-us/articles/35122361353239
- How Etsy keyword tools estimate volume: https://help.erank.com/blog/etsy-marketplace-insights-tool/, https://www.listifyai.net/blog/are-etsy-keyword-tools-accurate
- DataDome on Etsy: https://scrape.do/blog/etsy-scraping
