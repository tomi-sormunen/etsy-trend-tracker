"""Renders the report into a single static HTML page (no server needed; works on GitHub Pages)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

TEMPLATE = Path(__file__).parent / "templates" / "dashboard.html"
PLACEHOLDER = "/*__REPORT_JSON__*/null"


def render(report: dict[str, Any], site_dir: Path) -> Path:
    template = TEMPLATE.read_text(encoding="utf-8")
    if PLACEHOLDER not in template:
        raise RuntimeError(f"{TEMPLATE} is missing the {PLACEHOLDER} placeholder")
    # "</" is escaped so keyword text can never close the <script> tag early.
    payload = json.dumps(report, separators=(",", ":")).replace("</", "<\\/")
    site_dir.mkdir(parents=True, exist_ok=True)
    out = site_dir / "index.html"
    out.write_text(template.replace(PLACEHOLDER, payload), encoding="utf-8")
    (site_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return out
