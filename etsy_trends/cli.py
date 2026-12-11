"""Command-line entry point: python -m etsy_trends <command>."""

from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path

from . import analysis, collectors, config as config_module, dashboard, store
from .collectors.demo import DemoCollector
from .models import Observation, reporting_week, week_start

DEMO_DATA_FILE = Path("data/demo/observations.csv")
DEMO_SITE_DIR = Path("site-demo")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="etsy_trends", description="Weekly Etsy trend tracker")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    sub = parser.add_subparsers(dest="command", required=True)

    collect = sub.add_parser("collect", help="fetch one week of data from the enabled sources")
    collect.add_argument("--week", help="Monday of the week to collect (default: last completed week)")

    build = sub.add_parser("build", help="render the dashboard from stored data")
    build.add_argument("--week", help="week to report on (default: latest stored)")

    run = sub.add_parser("run", help="collect, then build (what the weekly workflow runs)")
    run.add_argument("--week", help="Monday of the week to collect (default: last completed week)")

    demo = sub.add_parser("demo", help="generate synthetic history and a demo dashboard")
    demo.add_argument("--weeks", type=int, default=26, help="weeks of synthetic history")

    args = parser.parse_args(argv)
    cfg = config_module.load(args.config)

    if args.command == "collect":
        collect_week(cfg, _week(args.week))
    elif args.command == "build":
        build_site(cfg.data_file, cfg.site_dir, args.week)
    elif args.command == "run":
        collect_week(cfg, _week(args.week))
        build_site(cfg.data_file, cfg.site_dir, None)
    elif args.command == "demo":
        run_demo(cfg, args.weeks)


def collect_week(cfg: config_module.Config, week: str) -> None:
    keywords = dict(cfg.keywords)
    observations: list[Observation] = []
    for collector in collectors.build(cfg):
        found = collector.collect(week, keywords)
        print(f"[{collector.name}] {len(found)} observations for week {week}")
        observations += found
        for o in found:  # hand discovered keywords to later collectors
            keywords.setdefault(o.keyword, o.category)
    total = store.upsert(cfg.data_file, observations)
    print(f"Stored {len(observations)} observations ({total} total) in {cfg.data_file}")


def build_site(data_file: Path, site_dir: Path, week: str | None) -> None:
    report = analysis.build_report(store.load(data_file), week)
    path = dashboard.render(report, site_dir)
    print(f"Dashboard for week {report['meta']['week']} written to {path}")


def run_demo(cfg: config_module.Config, weeks: int) -> None:
    data_file = cfg.root / DEMO_DATA_FILE
    last = dt.date.fromisoformat(reporting_week(dt.date.today()))
    demo = DemoCollector()
    observations = [
        o for i in range(weeks) for o in demo.collect((last - dt.timedelta(weeks=weeks - 1 - i)).isoformat(), cfg.keywords)
    ]
    store.upsert(data_file, observations)
    build_site(data_file, cfg.root / DEMO_SITE_DIR, None)


def _week(raw: str | None) -> str:
    if raw is None:
        return reporting_week(dt.date.today())
    day = dt.date.fromisoformat(raw)
    if week_start(day) != raw:
        raise ValueError(f"--week must be a Monday; {raw} is a {day:%A} (that week starts {week_start(day)})")
    return raw
