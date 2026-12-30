"""Tests for the interactive menu."""
from __future__ import annotations

from rich.console import Console

from src.config import OLLAMA_MODEL_PRESETS
from src.menu import choose_mode, choose_model, parse_tickers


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


def test_choose_model_finance_preset():
    assert choose_model(
        "gemma4:e2b", OLLAMA_MODEL_PRESETS, _console(), iter(["3"])
    ) == "FableForge-AI/nexus-finance:latest"


def test_choose_model_keeps_default():
    for answer in ("", "invalid", "0", "-1", "999"):
        assert choose_model(
            "gemma4:e4b", OLLAMA_MODEL_PRESETS, _console(), iter([answer])
        ) == "gemma4:e4b"


def test_choose_model_custom_tag():
    assert choose_model(
        "gemma4:e2b", OLLAMA_MODEL_PRESETS, _console(), iter(["4", "custom:latest"])
    ) == "custom:latest"


def test_choose_model_preserves_nonpreset_default():
    assert choose_model(
        "custom:latest", OLLAMA_MODEL_PRESETS, _console(), iter(["1"])
    ) == "custom:latest"
