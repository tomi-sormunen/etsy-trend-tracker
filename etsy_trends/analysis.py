"""Turns stored observations into the weekly report the dashboard renders."""

from __future__ import annotations

import datetime as dt
import statistics
from collections import defaultdict
from typing import Any

from .models import BUYING, DEMAND, DEMAND_GROWTH, MEDIAN_PRICE, METRICS, SUPPLY, Observation

TOP_N = 15
MOVERS_N = 10
HISTORY_KEYWORDS = 40

Row = dict[str, Any]


def build_report(observations: list[Observation], week: str | None = None) -> dict[str, Any]:
    weeks = sorted({o.week for o in observations})
    if not weeks:
        raise ValueError("No observations stored yet: run `collect` (or `demo`) first")
    week = week or weeks[-1]
    if week not in weeks:
        raise ValueError(f"No observations for week {week}; stored weeks: {weeks}")
    previous_week = max((w for w in weeks if w < week), default=None)

    tables = _rows_by_week(observations)
    rows = tables[week]
    previous = tables.get(previous_week, {}) if previous_week else {}
    _add_gap_scores(rows)

    current = sorted(rows.values(), key=lambda r: r["keyword"])
    return {
        "meta": {
            "week": week,
            "week_end": (dt.date.fromisoformat(week) + dt.timedelta(days=6)).isoformat(),
            "previous_week": previous_week,
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
            "sources": sorted({o.source for o in observations if o.week == week}),
            "keyword_count": len(rows),
            "weeks_stored": len(weeks),
            "is_demo": any(o.source == "demo" for o in observations),
        },
        "top_searched": _top(current, DEMAND, TOP_N),
        "top_buying": _top(current, BUYING, TOP_N),
        "gainers": [r for r in _top(current, DEMAND_GROWTH, MOVERS_N) if r[DEMAND_GROWTH] > 0],
        "drops": [r for r in _bottom(current, DEMAND_GROWTH, MOVERS_N) if r[DEMAND_GROWTH] < 0],
        "gaps": [r for r in _top(current, "gap_score", TOP_N) if r["gap_score"] > 0],
        "new_entrants": _top([r for r in current if DEMAND in r and r["keyword"] not in previous], DEMAND, TOP_N)
        if previous_week
        else [],
        "categories": _categories(current),
        "keywords": current,
        "history": _history(tables, weeks, _top(current, DEMAND, HISTORY_KEYWORDS)),
    }


def _rows_by_week(observations: list[Observation]) -> dict[str, dict[str, Row]]:
    """week -> keyword -> row; each metric is the mean across the sources that reported it."""
    values: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    categories: dict[tuple[str, str], str] = {}
    for o in sorted(observations, key=lambda o: o.source):
        values[(o.week, o.keyword)][o.metric].append(o.value)
        categories.setdefault((o.week, o.keyword), o.category)

    tables: dict[str, dict[str, Row]] = defaultdict(dict)
    for (week, keyword), metrics in values.items():
        row: Row = {"keyword": keyword, "category": categories[(week, keyword)]}
        for metric in METRICS:
            if metric in metrics:
                row[metric] = round(statistics.fmean(metrics[metric]), 2)
        tables[week][keyword] = row
    return tables


def _add_gap_scores(rows: dict[str, Row]) -> None:
    """gap_score = demand percentile - supply percentile, in [-1, 1].

    High when a keyword is searched more than most but has fewer listings than
    most: demand the market is not yet meeting.
    """
    both = [r for r in rows.values() if DEMAND in r and SUPPLY in r]
    if len(both) < 2:
        return
    demand_pct = _percentiles(both, DEMAND)
    supply_pct = _percentiles(both, SUPPLY)
    for r in both:
        r["gap_score"] = round(demand_pct[r["keyword"]] - supply_pct[r["keyword"]], 3)


def _percentiles(rows: list[Row], metric: str) -> dict[str, float]:
    ordered = sorted(rows, key=lambda r: r[metric])
    return {r["keyword"]: i / (len(ordered) - 1) for i, r in enumerate(ordered)}


def _top(rows: list[Row], metric: str, n: int) -> list[Row]:
    return sorted((r for r in rows if metric in r), key=lambda r: r[metric], reverse=True)[:n]


def _bottom(rows: list[Row], metric: str, n: int) -> list[Row]:
    return sorted((r for r in rows if metric in r), key=lambda r: r[metric])[:n]


def _categories(rows: list[Row]) -> list[Row]:
    grouped: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        grouped[r["category"]].append(r)
    result = []
    for category, members in grouped.items():
        demand = [r[DEMAND] for r in members if DEMAND in r]
        supply = [r[SUPPLY] for r in members if SUPPLY in r]
        result.append(
            {
                "category": category,
                "keywords": len(members),
                "avg_demand": round(statistics.fmean(demand), 1) if demand else None,
                "total_supply": round(sum(supply)) if supply else None,
            }
        )
    return sorted(result, key=lambda c: c["avg_demand"] or 0, reverse=True)


def _history(tables: dict[str, dict[str, Row]], weeks: list[str], keywords: list[Row]) -> dict[str, Any]:
    series = {}
    for r in keywords:
        k = r["keyword"]
        series[k] = {
            metric: [tables[w].get(k, {}).get(metric) for w in weeks] for metric in (DEMAND, BUYING, SUPPLY, MEDIAN_PRICE)
        }
    return {"weeks": weeks, "series": series}
