"""Observation storage: one long-format CSV, committed to the repository.

A plain CSV keeps the history diff-able in git and readable in any spreadsheet.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .models import Observation

FIELDS = ("week", "source", "keyword", "category", "metric", "value")


def load(path: Path) -> list[Observation]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return [
            Observation(
                week=row["week"],
                source=row["source"],
                keyword=row["keyword"],
                category=row["category"],
                metric=row["metric"],
                value=float(row["value"]),
            )
            for row in csv.DictReader(f)
        ]


def upsert(path: Path, new: list[Observation]) -> int:
    """Merge `new` into the store; a re-run for the same week/source/keyword/metric replaces the old value."""
    merged = {_key(o): o for o in load(path)}
    for o in new:
        merged[_key(o)] = o
    rows = sorted(merged.values(), key=lambda o: (o.week, o.source, o.keyword, o.metric))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        for o in rows:
            writer.writerow([o.week, o.source, o.keyword, o.category, o.metric, f"{o.value:g}"])
    return len(rows)


def _key(o: Observation) -> tuple[str, str, str, str]:
    return (o.week, o.source, o.keyword, o.metric)
