"""Synthetic, deterministic data so the dashboard can be explored before any API access exists.

Used only by `python -m etsy_trends demo`, which writes to a separate data file.
Every number it produces is made up; the dashboard shows a DEMO banner for it.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import math
import random

from ..models import BUYING, DEMAND, DEMAND_GROWTH, MEDIAN_PRICE, SUPPLY, Observation

EPOCH = dt.date(2026, 1, 5)  # a Monday; week index 0


class DemoCollector:
    name = "demo"

    def collect(self, week: str, keywords: dict[str, str]) -> list[Observation]:
        index = (dt.date.fromisoformat(week) - EPOCH).days // 7
        observations = []
        for keyword, category in keywords.items():
            profile = _profile(keyword)
            now = _demand(profile, index)
            before = _demand(profile, index - 1)
            noise = random.Random(f"{keyword}|{week}")
            values = {
                DEMAND: now,
                DEMAND_GROWTH: round((now - before) / before * 100, 1),
                SUPPLY: round(profile["supply"] * (1 + 0.004 * index) * noise.uniform(0.97, 1.03)),
                BUYING: round(now * profile["conversion"] * noise.uniform(0.8, 1.2)),
                MEDIAN_PRICE: round(profile["price"] * noise.uniform(0.95, 1.05), 2),
            }
            observations += [Observation(week, self.name, keyword, category, m, float(v)) for m, v in values.items()]
        return observations


def _profile(keyword: str) -> dict[str, float]:
    rng = random.Random(int(hashlib.sha256(keyword.encode()).hexdigest(), 16))
    return {
        "base": rng.uniform(10, 55),
        "slope": rng.uniform(-0.5, 0.7),
        "amplitude": rng.uniform(2, 18),
        "phase": rng.uniform(0, 2 * math.pi),
        "supply": 10 ** rng.uniform(2.5, 5.2),
        "conversion": rng.uniform(1, 12),
        "price": rng.uniform(8, 120),
    }


def _demand(p: dict[str, float], index: int) -> float:
    wobble = random.Random(f"{p['base']}|{index}").uniform(-3, 3)
    value = p["base"] + p["slope"] * index + p["amplitude"] * math.sin(2 * math.pi * index / 52 + p["phase"]) + wobble
    return round(min(100.0, max(1.0, value)), 1)
