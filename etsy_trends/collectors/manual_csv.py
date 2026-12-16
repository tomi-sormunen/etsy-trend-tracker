"""Hand-entered numbers, one CSV per week: <directory>/<week>.csv

This is how data you look up yourself gets into the tracker, for example from
Etsy's own Marketplace Insights tool in Shop Manager (real Etsy search data,
a limited number of lookups per week) or from a paid tool such as eRank.

Columns: keyword, category, then any of the canonical metric columns
(demand, demand_growth_wow_pct, supply, buying, median_price). Blank cells are skipped.
"""

from __future__ import annotations

import csv
from pathlib import Path

from ..models import METRICS, Observation, normalize_keyword

REQUIRED = ("keyword", "category")


class ManualCsvCollector:
    name = "manual_csv"

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def collect(self, week: str, keywords: dict[str, str]) -> list[Observation]:
        path = self._directory / f"{week}.csv"
        if not path.exists():
            print(f"[manual_csv] no file for this week ({path}), nothing to import")
            return []

        with path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            columns = reader.fieldnames or []
            unknown = set(columns) - set(REQUIRED) - set(METRICS)
            if missing := [c for c in REQUIRED if c not in columns]:
                raise ValueError(f"{path}: missing required column(s) {missing}")
            if unknown:
                raise ValueError(f"{path}: unknown column(s) {sorted(unknown)}; allowed metrics are {METRICS}")

            observations = []
            for row in reader:
                keyword = normalize_keyword(row["keyword"])
                category = row["category"].strip() or keywords.get(keyword, "Uncategorised")
                for metric in METRICS:
                    cell = (row.get(metric) or "").strip()
                    if cell:
                        observations.append(Observation(week, self.name, keyword, category, metric, float(cell)))
            return observations
