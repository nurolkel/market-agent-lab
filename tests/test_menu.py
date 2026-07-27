"""Tests for the interactive menu."""
from __future__ import annotations

from rich.console import Console

from src.menu import choose_mode, parse_tickers


def _console() -> Console:
    return Console(record=True)


def test_choose_mode_run_once():
    result = choose_mode(_console(), input_stream=iter(["1"]))
    assert result == ("once", None, None)


def test_choose_mode_continuous_4h():
    result = choose_mode(_console(), input_stream=iter(["2", "4"]))
    assert result == ("continuous", 4.0, None)


def test_choose_mode_continuous_invalid_defaults_to_4h():
    result = choose_mode(_console(), input_stream=iter(["2", "99"]))
    assert result == ("continuous", 4.0, None)


def test_choose_mode_custom_tickers():
    result = choose_mode(_console(), input_stream=iter(["3", "aapl, tsla, AAPL"]))
    assert result == ("custom", None, ["AAPL", "TSLA"])


def test_choose_mode_exit():
    result = choose_mode(_console(), input_stream=iter(["4"]))
    assert result == ("exit", None, None)


def test_choose_mode_portfolio_review():
    result = choose_mode(_console(), input_stream=iter(["5"]))
    assert result == ("portfolio", None, None)


def test_choose_mode_invalid_defaults_to_exit():
    result = choose_mode(_console(), input_stream=iter(["99"]))
    assert result == ("exit", None, None)


def test_parse_tickers_dedupes_and_uppercases():
    assert parse_tickers("aapl, TSLA, aapl,  ") == ["AAPL", "TSLA"]


def test_parse_tickers_empty_input():
    assert parse_tickers("  ,  ") == []
