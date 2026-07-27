"""Tests for universe assembly: dedupe, ETF flagging, cache and fallback."""
from __future__ import annotations

import json
from pathlib import Path

from src.config import AppConfig
from src.universe import UniverseBuilder


def _cfg(tmp_path, **overrides) -> AppConfig:
    return AppConfig(cache_dir=str(tmp_path), **overrides)


def test_dedupe_preserves_order(tmp_path):
    cfg = _cfg(tmp_path, scan_dow=False, scan_sp500=False, scan_etfs=False)
    builder = UniverseBuilder(cfg, sp500_loader=lambda: [])

    universe = builder.build(["NVDA", "NVDA"], ["AAPL", "AAPL", "INTC"])
    assert universe.tickers == ["NVDA", "AAPL", "INTC"]
    assert len(universe.tickers) == len(set(universe.tickers))


def test_fallback_used_when_fetch_fails(tmp_path):
    def boom() -> list[str]:
        raise RuntimeError("no network")

    cfg = _cfg(tmp_path, scan_dow=False, scan_sp500=True, scan_etfs=False)
    builder = UniverseBuilder(cfg, sp500_loader=boom)

    universe = builder.build([], [])
    assert "ABBV" in universe.tickers  # only present in the static fallback list


def test_fresh_cache_used_without_calling_loader(tmp_path):
    calls = {"n": 0}

    def loader() -> list[str]:
        calls["n"] += 1
        raise RuntimeError("should not be called when cache is fresh")

    (Path(tmp_path) / "sp500.json").write_text(json.dumps(["CACHEDX", "CACHEDY"]))
    cfg = _cfg(tmp_path, scan_dow=False, scan_sp500=True, scan_etfs=False)
    builder = UniverseBuilder(cfg, sp500_loader=loader)

    universe = builder.build([], [])
    assert "CACHEDX" in universe.tickers
    assert calls["n"] == 0


def test_etf_flagging(tmp_path):
    cfg = _cfg(tmp_path, scan_dow=False, scan_sp500=False, scan_etfs=True)
    builder = UniverseBuilder(cfg, sp500_loader=lambda: [])

    universe = builder.build(["NVDA"], [])
    assert universe.is_etf("SPY") is True
    assert universe.is_etf("NVDA") is False


def test_build_custom_limits_to_tickers_and_flags_etfs(tmp_path):
    cfg = _cfg(tmp_path)
    builder = UniverseBuilder(cfg, sp500_loader=lambda: [])

    universe = builder.build_custom(["aapl", "SPY", "TSLA", "spy"])
    assert universe.tickers == ["AAPL", "SPY", "TSLA"]
    assert universe.is_etf("SPY") is True
    assert universe.is_etf("AAPL") is False
    assert universe.is_etf("TSLA") is False
