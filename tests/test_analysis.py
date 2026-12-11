from pathlib import Path

import pytest

from etsy_trends import analysis, dashboard, store
from etsy_trends.models import BUYING, DEMAND, DEMAND_GROWTH, SUPPLY, Observation, reporting_week, week_start


def obs(week, keyword, metric, value, source="s", category="c"):
    return Observation(week, source, keyword, category, metric, value)


W1, W2 = "2026-11-23", "2026-11-30"


def sample():
    return [
        obs(W1, "a", DEMAND, 50),
        obs(W2, "a", DEMAND, 90), obs(W2, "a", SUPPLY, 100), obs(W2, "a", DEMAND_GROWTH, 40),
        obs(W2, "b", DEMAND, 30), obs(W2, "b", SUPPLY, 90000), obs(W2, "b", DEMAND_GROWTH, -20),
        obs(W2, "c", DEMAND, 60), obs(W2, "c", SUPPLY, 5000), obs(W2, "c", BUYING, 12),
    ]


def test_report_ranks_searches_movers_and_gaps():
    report = analysis.build_report(sample())
    assert report["meta"]["week"] == W2
    assert report["meta"]["previous_week"] == W1
    assert [r["keyword"] for r in report["top_searched"]] == ["a", "c", "b"]
    assert [r["keyword"] for r in report["gainers"]] == ["a"]
    assert [r["keyword"] for r in report["drops"]] == ["b"]
    assert [r["keyword"] for r in report["top_buying"]] == ["c"]
    # a: highest demand, fewest listings -> gap 1.0; b: lowest demand, most listings -> -1.0 (excluded)
    assert [(r["keyword"], r["gap_score"]) for r in report["gaps"]] == [("a", 1.0)]
    assert [r["keyword"] for r in report["new_entrants"]] == ["c", "b"]
    assert report["history"]["series"]["a"]["demand"] == [50, 90]


def test_metrics_from_several_sources_are_averaged():
    report = analysis.build_report([obs(W2, "a", DEMAND, 40, "x"), obs(W2, "a", DEMAND, 60, "y")])
    assert report["keywords"][0][DEMAND] == 50


def test_report_requires_data():
    with pytest.raises(ValueError, match="No observations"):
        analysis.build_report([])


def test_store_upsert_replaces_same_key(tmp_path: Path):
    path = tmp_path / "obs.csv"
    store.upsert(path, [obs(W2, "a", DEMAND, 1)])
    store.upsert(path, [obs(W2, "a", DEMAND, 2), obs(W2, "b", DEMAND, 3)])
    assert sorted((o.keyword, o.value) for o in store.load(path)) == [("a", 2.0), ("b", 3.0)]


def test_dashboard_embeds_report_safely(tmp_path: Path):
    report = analysis.build_report([obs(W2, "</script><b>", DEMAND, 1)])
    html = dashboard.render(report, tmp_path).read_text()
    assert "</script><b>" not in html
    assert "<\\/script><b>" in html


def test_weeks():
    import datetime as dt

    assert week_start(dt.date(2026, 12, 3)) == "2026-11-30"
    assert reporting_week(dt.date(2026, 12, 7)) == "2026-11-30"  # Monday run reports the week just ended


def test_unknown_metric_rejected():
    with pytest.raises(ValueError, match="Unknown metric"):
        obs(W2, "a", "sales", 1)
