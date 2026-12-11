"""Search demand from the official Pinterest Trends API (v5).

Pinterest is a leading indicator for handmade/gift/decor demand and, unlike
Etsy, publishes keyword search trends through a documented API.

Endpoint: GET https://api.pinterest.com/v5/trends/keywords/{region}/top/{trend_type}
  - trend_type "monthly": keywords with the highest search volume in the last month
  - trend_type "growing": keywords with high upward growth over the last quarter
Each trend carries pct_growth_wow and a weekly 0-100 `time_series`. With
normalize_against_group=true the series are scaled against the group's peak,
so the latest value is comparable across the keywords of one response.
"""

from __future__ import annotations

from typing import Any

from ..models import DEMAND, DEMAND_GROWTH, Observation, normalize_keyword
from .http import GetJson, get_json

URL = "https://api.pinterest.com/v5/trends/keywords/{region}/top/{trend_type}"
DISCOVERED = "Discovered (Pinterest)"


class PinterestCollector:
    name = "pinterest"

    def __init__(self, token: str, region: str, interests: list[str], fetch: GetJson = get_json) -> None:
        self._headers = {"Authorization": f"Bearer {token}"}
        self._region = region
        self._interests = interests
        self._fetch = fetch

    def collect(self, week: str, keywords: dict[str, str]) -> list[Observation]:
        observations: list[Observation] = []
        seen: set[str] = set()

        # Demand and growth for the most-searched keywords.
        for trend in self._trends("monthly"):
            keyword = normalize_keyword(trend["keyword"])
            category = keywords.get(keyword, DISCOVERED)
            seen.add(keyword)
            observations.append(self._obs(week, keyword, category, DEMAND, _latest(trend["time_series"])))
            observations.append(self._obs(week, keyword, category, DEMAND_GROWTH, trend["pct_growth_wow"]))

        # Fast risers that are not (yet) high-volume: growth only. Their 0-100 series is
        # normalised within a different group, so it is not comparable with the demand above.
        for trend in self._trends("growing"):
            keyword = normalize_keyword(trend["keyword"])
            if keyword in seen:
                continue
            category = keywords.get(keyword, DISCOVERED)
            observations.append(self._obs(week, keyword, category, DEMAND_GROWTH, trend["pct_growth_wow"]))

        return observations

    def _trends(self, trend_type: str) -> list[dict[str, Any]]:
        url = URL.format(region=self._region, trend_type=trend_type)
        params = {"interests": self._interests, "limit": 50, "normalize_against_group": "true"}
        return self._fetch(url, params, self._headers)["trends"]

    def _obs(self, week: str, keyword: str, category: str, metric: str, value: float) -> Observation:
        return Observation(week, self.name, keyword, category, metric, float(value))


def _latest(time_series: dict[str, int]) -> int:
    """Value of the most recent week in a {"YYYY-MM-DD": value} series."""
    return time_series[max(time_series)]
