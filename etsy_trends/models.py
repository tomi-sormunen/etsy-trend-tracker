"""Shared data types: the one record every collector produces."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

# The canonical metrics. Every collector maps its raw data onto these names,
# so analysis never needs to know where a number came from.
DEMAND = "demand"  # relative search volume, 0-100, comparable across keywords within one source/week
DEMAND_GROWTH = "demand_growth_wow_pct"  # week-over-week % change in searches, as reported by the source
SUPPLY = "supply"  # number of active Etsy listings matching the keyword
BUYING = "buying"  # buying-interest proxy: favourites gained this week on the keyword's top listings
MEDIAN_PRICE = "median_price"  # median price of the keyword's top listings

METRICS = (DEMAND, DEMAND_GROWTH, SUPPLY, BUYING, MEDIAN_PRICE)


@dataclass(frozen=True)
class Observation:
    week: str  # ISO date of the Monday that starts the week the data describes
    source: str
    keyword: str
    category: str
    metric: str
    value: float

    def __post_init__(self) -> None:
        if self.metric not in METRICS:
            raise ValueError(f"Unknown metric {self.metric!r}; expected one of {METRICS}")
        if not self.keyword:
            raise ValueError("Observation keyword must not be empty")


def normalize_keyword(raw: str) -> str:
    return " ".join(raw.lower().split())


def week_start(day: dt.date) -> str:
    """The Monday of the ISO week containing `day`, as an ISO date string."""
    return (day - dt.timedelta(days=day.weekday())).isoformat()


def reporting_week(today: dt.date) -> str:
    """The most recent *completed* week: run on a Monday, report the week that just ended."""
    return week_start(today - dt.timedelta(days=7))
