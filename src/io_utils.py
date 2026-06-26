"""Small I/O and collection helpers shared across the project.

Kept dependency-free (only stdlib) so any module can use them without creating
import cycles.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable


def load_json(path: str | Path) -> Any:
    """Load and parse a JSON file."""
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def dump_json(path: str | Path, data: Any) -> None:
    """Write ``data`` to ``path`` as pretty-printed JSON, creating parents."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)


def normalize_tickers(tickers: Iterable[str]) -> list[str]:
    """Uppercase, strip, drop blanks and de-duplicate while preserving order.

    The watchlist/portfolio files are maintained by hand, so this is where we
    defensively remove duplicates (e.g. ``INTC`` listed twice) instead of
    rewriting the user's files.
    """
    seen: set[str] = set()
    result: list[str] = []
    for raw in tickers:
        if raw is None:
            continue
        ticker = str(raw).strip().upper()
        if not ticker or ticker in seen:
            continue
        seen.add(ticker)
        result.append(ticker)
    return result
