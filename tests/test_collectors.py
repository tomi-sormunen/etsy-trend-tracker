import json
from pathlib import Path

import pytest

from etsy_trends.collectors.etsy_api import EtsyApiCollector
from etsy_trends.collectors.manual_csv import ManualCsvCollector
from etsy_trends.collectors.pinterest import DISCOVERED, PinterestCollector
from etsy_trends.models import BUYING, DEMAND, DEMAND_GROWTH, MEDIAN_PRICE, SUPPLY


def by_metric(observations):
    return {(o.keyword, o.metric): o.value for o in observations}


def test_pinterest_maps_monthly_to_demand_and_growing_to_growth_only():
    calls = []

    def fetch(url, params, headers):
        calls.append((url, params, headers))
        if url.endswith("/monthly"):
            return {"trends": [{"keyword": "Boho Wall Art", "pct_growth_wow": 12,
                                "time_series": {"2026-11-23": 40, "2026-11-30": 55}}]}
        return {"trends": [{"keyword": "boho wall art", "pct_growth_wow": 12, "time_series": {"2026-11-30": 99}},
                           {"keyword": "tinsel earrings", "pct_growth_wow": 340, "time_series": {"2026-11-30": 80}}]}

    collector = PinterestCollector("token", "US", ["home_decor"], fetch=fetch)
    obs = collector.collect("2026-11-30", {"boho wall art": "Home decor"})
    values = by_metric(obs)

    assert values[("boho wall art", DEMAND)] == 55  # latest week of the series
    assert values[("boho wall art", DEMAND_GROWTH)] == 12
    assert values[("tinsel earrings", DEMAND_GROWTH)] == 340
    assert ("tinsel earrings", DEMAND) not in values  # different normalisation group
    assert {o.keyword: o.category for o in obs} == {"boho wall art": "Home decor", "tinsel earrings": DISCOVERED}
    url, params, headers = calls[0]
    assert url == "https://api.pinterest.com/v5/trends/keywords/US/top/monthly"
    assert params["normalize_against_group"] == "true"
    assert headers == {"Authorization": "Bearer token"}


def listing(listing_id, favorites, amount=2000, currency="USD"):
    return {"listing_id": listing_id, "num_favorers": favorites,
            "price": {"amount": amount, "divisor": 100, "currency_code": currency}}


def test_etsy_api_supply_price_and_weekly_favorites_gained(tmp_path: Path):
    state = tmp_path / "favorites.json"
    pages = iter([
        {"count": 5000, "results": [listing(1, 10), listing(2, 50, 4000), listing(3, 0, 999999, "EUR")]},
        {"count": 5100, "results": [listing(1, 25), listing(2, 45, 4000), listing(4, 70)]},
    ])
    seen_headers = []

    def fetch(url, params, headers):
        seen_headers.append(headers)
        assert params == {"keywords": "mushroom lamp", "limit": 100, "sort_on": "score"}
        return next(pages)

    def collector():
        return EtsyApiCollector("key", "secret", state, 100, "USD", fetch=fetch, sleep=lambda s: None)

    first = by_metric(collector().collect("2026-11-23", {"mushroom lamp": "Home decor"}))
    assert first[("mushroom lamp", SUPPLY)] == 5000
    assert first[("mushroom lamp", MEDIAN_PRICE)] == 30.0  # EUR listing excluded
    assert ("mushroom lamp", BUYING) not in first  # no baseline yet

    second = by_metric(collector().collect("2026-11-30", {"mushroom lamp": "Home decor"}))
    # listing 1: +15, listing 2: -5 ignored, listing 4: new, no baseline
    assert second[("mushroom lamp", BUYING)] == 15
    assert seen_headers[0] == {"x-api-key": "key:secret"}
    assert sorted(json.loads(state.read_text())) == ["2026-11-23", "2026-11-30"]


def test_etsy_api_rerun_of_same_week_uses_previous_week_as_baseline(tmp_path: Path):
    state = tmp_path / "favorites.json"
    state.write_text(json.dumps({"2026-11-16": {"x": {"1": 0}}, "2026-11-23": {"x": {"1": 10}}}))
    fetch = lambda url, params, headers: {"count": 1, "results": [listing(1, 30)]}  # noqa: E731
    collector = EtsyApiCollector("k", "s", state, 100, "USD", fetch=fetch, sleep=lambda s: None)
    values = by_metric(collector.collect("2026-11-23", {"x": "c"}))
    assert values[("x", BUYING)] == 30  # against 2026-11-16, one week earlier


def test_manual_csv_reads_metric_columns_and_skips_blanks(tmp_path: Path):
    (tmp_path / "2026-11-30.csv").write_text(
        "keyword,category,demand,supply\nCrochet Top,Clothing,72,\nwavy mirror,,,1200\n", encoding="utf-8"
    )
    obs = ManualCsvCollector(tmp_path).collect("2026-11-30", {"wavy mirror": "Home decor"})
    assert by_metric(obs) == {("crochet top", DEMAND): 72, ("wavy mirror", SUPPLY): 1200}
    assert {o.keyword: o.category for o in obs} == {"crochet top": "Clothing", "wavy mirror": "Home decor"}


def test_manual_csv_rejects_unknown_columns(tmp_path: Path):
    (tmp_path / "2026-11-30.csv").write_text("keyword,category,searches\nx,y,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown column"):
        ManualCsvCollector(tmp_path).collect("2026-11-30", {})


def test_manual_csv_missing_file_imports_nothing(tmp_path: Path):
    assert ManualCsvCollector(tmp_path).collect("2026-11-30", {}) == []
