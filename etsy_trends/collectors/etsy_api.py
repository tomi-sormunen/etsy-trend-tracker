"""Supply, price and a buying-interest proxy from the official Etsy Open API v3.

IMPORTANT: Etsy's API Terms (updated 16 June 2025) prohibit using the API "to
collect, scan, or otherwise request Etsy content for purposes of analytics ...
unless expressly authorised in writing by Etsy". This collector refuses to run
unless config.toml sets `authorized_by_etsy = true`, which you should only do
once you hold that written authorisation. See README "Data sources".

Endpoint: GET https://openapi.etsy.com/v3/application/listings/active
  keywords, limit (<=100), sort_on=score  ->  {"count": N, "results": [ShopListing...]}
Auth: header `x-api-key: <keystring>:<shared_secret>` (required since 9 Feb 2026).

Per keyword this records:
  supply        `count`: active listings matching the keyword
  median_price  median price of the top results in the configured currency
  buying        favourites gained per week on top listings seen in the previous
                snapshot. Etsy exposes no sales data for other shops' listings;
                favourite velocity is the closest signal the API offers.
"""

from __future__ import annotations

import datetime as dt
import json
import statistics
import time
from pathlib import Path
from typing import Any, Callable

from ..models import BUYING, MEDIAN_PRICE, SUPPLY, Observation
from .http import GetJson, get_json

URL = "https://openapi.etsy.com/v3/application/listings/active"
SECONDS_BETWEEN_CALLS = 0.25  # stay well under the per-second app limit

Favorites = dict[str, dict[str, int]]  # keyword -> listing_id -> num_favorers


class EtsyApiCollector:
    name = "etsy_api"

    def __init__(
        self,
        keystring: str,
        shared_secret: str,
        state_file: Path,
        listings_per_keyword: int,
        currency: str,
        fetch: GetJson = get_json,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not 1 <= listings_per_keyword <= 100:
            raise ValueError("listings_per_keyword must be between 1 and 100 (Etsy's page-size limit)")
        self._headers = {"x-api-key": f"{keystring}:{shared_secret}"}
        self._state_file = state_file
        self._limit = listings_per_keyword
        self._currency = currency
        self._fetch = fetch
        self._sleep = sleep

    def collect(self, week: str, keywords: dict[str, str]) -> list[Observation]:
        snapshots = self._load_snapshots()
        baseline_week = max((w for w in snapshots if w < week), default=None)
        baseline: Favorites = snapshots[baseline_week] if baseline_week else {}
        weeks_elapsed = _weeks_between(baseline_week, week) if baseline_week else 0

        observations: list[Observation] = []
        current: Favorites = {}
        for keyword, category in keywords.items():
            data = self._fetch(URL, {"keywords": keyword, "limit": self._limit, "sort_on": "score"}, self._headers)
            results: list[dict[str, Any]] = data["results"]
            observations.append(Observation(week, self.name, keyword, category, SUPPLY, float(data["count"])))

            prices = [
                r["price"]["amount"] / r["price"]["divisor"]
                for r in results
                if r["price"]["currency_code"] == self._currency
            ]
            if prices:
                observations.append(
                    Observation(week, self.name, keyword, category, MEDIAN_PRICE, statistics.median(prices))
                )

            favorites = {str(r["listing_id"]): int(r["num_favorers"]) for r in results}
            current[keyword] = favorites
            if keyword in baseline:
                gained = _favorites_gained(baseline[keyword], favorites) / weeks_elapsed
                observations.append(Observation(week, self.name, keyword, category, BUYING, gained))

            self._sleep(SECONDS_BETWEEN_CALLS)

        # Keep only this week's snapshot and its baseline: enough for the next run.
        kept = {week: current} | ({baseline_week: baseline} if baseline_week else {})
        self._save_snapshots(kept)
        return observations

    def _load_snapshots(self) -> dict[str, Favorites]:
        if not self._state_file.exists():
            return {}
        return json.loads(self._state_file.read_text(encoding="utf-8"))

    def _save_snapshots(self, snapshots: dict[str, Favorites]) -> None:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        self._state_file.write_text(json.dumps(snapshots, sort_keys=True), encoding="utf-8")


def _favorites_gained(before: dict[str, int], after: dict[str, int]) -> int:
    """Favourites gained on listings present in both snapshots (un-favourites are ignored)."""
    return sum(max(0, after[lid] - before[lid]) for lid in after if lid in before)


def _weeks_between(earlier: str, later: str) -> int:
    return (dt.date.fromisoformat(later) - dt.date.fromisoformat(earlier)).days // 7
