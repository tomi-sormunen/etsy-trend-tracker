"""The single HTTP entry point collectors use, so tests can swap it out."""

from __future__ import annotations

from typing import Any, Callable

import requests

GetJson = Callable[[str, dict[str, Any], dict[str, str]], Any]

TIMEOUT_SECONDS = 30


def get_json(url: str, params: dict[str, Any], headers: dict[str, str]) -> Any:
    response = requests.get(url, params=params, headers=headers, timeout=TIMEOUT_SECONDS)
    if not response.ok:
        raise RuntimeError(f"GET {response.url} failed with {response.status_code}: {response.text[:500]}")
    return response.json()
