"""Tests for YFinanceProvider (network mocked out)."""
from __future__ import annotations

from unittest.mock import patch

import pandas as pd

from src.market_data import YFinanceProvider


class FakeProgress:
    """Records add_task/advance calls so we can assert progress behavior."""

    def __init__(self) -> None:
        self.tasks: list[dict] = []
        self.advances: list[tuple[int, int]] = []

    def add_task(self, description: str, total: int) -> int:
        task_id = len(self.tasks)
        self.tasks.append({"description": description, "total": total, "completed": 0})
        return task_id

    def advance(self, task_id: int, amount: int = 1) -> None:
        self.advances.append((task_id, amount))
        self.tasks[task_id]["completed"] += amount


def _make_frame(tickers: list[str]) -> pd.DataFrame:
    """Build a yfinance-style multi-index DataFrame for the given tickers."""
    data: dict[tuple[str, str], list[float]] = {}
    for ticker in tickers:
        data[(ticker, "Close")] = [1.0, 2.0, 3.0]
    frame = pd.DataFrame(data)
    frame.columns = pd.MultiIndex.from_tuples(frame.columns)
    return frame


def test_download_history_without_progress():
    provider = YFinanceProvider(chunk_size=2)
    with patch("src.market_data.yf.download", return_value=_make_frame(["AAPL", "MSFT"])):
        result = provider.download_history(["AAPL", "MSFT"])
    assert set(result.keys()) == {"AAPL", "MSFT"}
    assert len(result["AAPL"]) == 3


def test_download_history_with_progress_advances_by_extracted_tickers():
    progress = FakeProgress()
    provider = YFinanceProvider(chunk_size=2, progress=progress)
    with patch("src.market_data.yf.download", return_value=_make_frame(["AAPL", "MSFT"])):
        result = provider.download_history(["AAPL", "MSFT", "TSLA"])

    # Only AAPL and MSFT were returned by the mocked download.
    assert set(result.keys()) == {"AAPL", "MSFT"}
    assert len(progress.tasks) == 1
    assert progress.tasks[0]["description"] == "Downloading price history"
    assert progress.tasks[0]["total"] == 3
    assert progress.advances == [(0, 2)]
    assert progress.tasks[0]["completed"] == 2


def test_download_history_no_tickers_creates_no_task():
    progress = FakeProgress()
    provider = YFinanceProvider(progress=progress)
    result = provider.download_history([])
    assert result == {}
    assert progress.tasks == []


def test_download_history_failed_chunk_does_not_advance_progress():
    progress = FakeProgress()
    provider = YFinanceProvider(chunk_size=2, progress=progress)

    def fake_download(*args, **kwargs):
        raise RuntimeError("network error")

    with patch("src.market_data.yf.download", side_effect=fake_download):
        result = provider.download_history(["AAPL", "MSFT"])

    assert result == {}
    assert progress.tasks[0]["total"] == 2
    assert progress.advances == []
