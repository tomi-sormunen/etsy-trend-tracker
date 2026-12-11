"""Loads config.toml into a typed Config."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import normalize_keyword


@dataclass(frozen=True)
class Config:
    root: Path
    data_file: Path
    state_dir: Path
    site_dir: Path
    keywords: dict[str, str]  # keyword -> category
    enabled_sources: list[str]
    sources: dict[str, dict[str, Any]]  # per-source settings, keyed by source name


def load(path: Path) -> Config:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    root = path.parent.resolve()
    output = raw["output"]

    keywords: dict[str, str] = {}
    for category, words in raw["keywords"].items():
        for word in words:
            keywords[normalize_keyword(word)] = category

    enabled = list(raw["sources"]["enabled"])
    settings = {name: raw["sources"].get(name, {}) for name in enabled}

    return Config(
        root=root,
        data_file=root / output["data_file"],
        state_dir=root / output["state_dir"],
        site_dir=root / output["site_dir"],
        keywords=keywords,
        enabled_sources=enabled,
        sources=settings,
    )
