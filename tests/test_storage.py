"""Tests for MetricsStore (SQLite, no network)."""
from __future__ import annotations

from src.metrics import TickerMetrics
from src.storage import MetricsStore


def _make_metrics(ticker: str, price: float) -> TickerMetrics:
    metrics = TickerMetrics(ticker=ticker)
    metrics.price = price
    metrics.rsi14 = 42.0
    return metrics


def test_init_creates_database(tmp_path):
    db = tmp_path / "market.db"
    assert not db.exists()
    MetricsStore(db_path=str(db))
    assert db.exists()


def test_save_and_get_latest_metrics(tmp_path):
    store = MetricsStore(db_path=str(tmp_path / "market.db"))
    metrics = {"AAPL": _make_metrics("AAPL", 150.0)}
    run_id = store.save_run(
        as_of="2026-06-30",
        mode="full",
        report_path="reports/2026_06_30.md",
        metrics_by_ticker=metrics,
    )

    assert isinstance(run_id, int)
    latest = store.get_latest_metrics("AAPL")
    assert latest is not None
    assert latest["ticker"] == "AAPL"
    assert latest["price"] == 150.0
    assert latest["rsi14"] == 42.0


def test_save_converts_nan_to_none(tmp_path):
    store = MetricsStore(db_path=str(tmp_path / "market.db"))
    metrics = {"TSLA": TickerMetrics(ticker="TSLA")}  # all defaults are NaN
    store.save_run(
        as_of="2026-06-30",
        mode="full",
        report_path="reports/2026_06_30.md",
        metrics_by_ticker=metrics,
    )
    latest = store.get_latest_metrics("TSLA")
    assert latest is not None
    assert latest["price"] is None
    assert latest["rsi14"] is None


def test_get_latest_metrics_returns_none_for_unknown_ticker(tmp_path):
    store = MetricsStore(db_path=str(tmp_path / "market.db"))
    assert store.get_latest_metrics("UNKNOWN") is None


def test_get_runs_returns_newest_first(tmp_path):
    store = MetricsStore(db_path=str(tmp_path / "market.db"))
    store.save_run("2026-06-29", "full", "reports/29.md", {})
    store.save_run("2026-06-30", "custom", "reports/30.md", {})

    runs = store.get_runs(limit=2)
    assert len(runs) == 2
    assert runs[0].as_of == "2026-06-30"
    assert runs[0].mode == "custom"
    assert runs[1].as_of == "2026-06-29"


def test_get_run_metrics(tmp_path):
    store = MetricsStore(db_path=str(tmp_path / "market.db"))
    metrics = {"AAPL": _make_metrics("AAPL", 150.0)}
    run_id = store.save_run("2026-06-30", "full", "reports/30.md", metrics)
    result = store.get_run_metrics(run_id)
    assert result["AAPL"]["ticker"] == "AAPL"
    assert result["AAPL"]["price"] == 150.0
    assert result["AAPL"]["rsi14"] == 42.0
