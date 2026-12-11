"""Builds the configured collectors. Each one turns a source into canonical Observations.

Collectors run in the order listed in config.toml. Keywords a collector
discovers (e.g. Pinterest's trending keywords) are passed on to the ones after
it, so put discovery sources before enrichment sources (etsy_api).
"""

from __future__ import annotations

import os
from typing import Protocol

from ..config import Config
from ..models import Observation
from .etsy_api import EtsyApiCollector
from .manual_csv import ManualCsvCollector
from .pinterest import PinterestCollector


class Collector(Protocol):
    name: str

    def collect(self, week: str, keywords: dict[str, str]) -> list[Observation]: ...


def build(config: Config) -> list[Collector]:
    return [_build_one(name, config) for name in config.enabled_sources]


def _build_one(name: str, config: Config) -> Collector:
    settings = config.sources[name]
    if name == "pinterest":
        return PinterestCollector(
            token=_env("PINTEREST_ACCESS_TOKEN"),
            region=settings["region"],
            interests=settings["interests"],
        )
    if name == "etsy_api":
        if settings.get("authorized_by_etsy") is not True:
            raise RuntimeError(
                "etsy_api is enabled but `authorized_by_etsy` is not true in config.toml. Etsy's API Terms "
                "forbid using the API for analytics without Etsy's written authorisation. See README."
            )
        return EtsyApiCollector(
            keystring=_env("ETSY_API_KEYSTRING"),
            shared_secret=_env("ETSY_SHARED_SECRET"),
            state_file=config.state_dir / "etsy_favorites.json",
            listings_per_keyword=settings["listings_per_keyword"],
            currency=settings["currency"],
        )
    if name == "manual_csv":
        return ManualCsvCollector(directory=config.root / settings["directory"])
    raise ValueError(f"Unknown source {name!r} in config.toml")


def _env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Environment variable {name} is required by an enabled source but is not set")
    return value
