"""Tests for environment-variable parsing in AppConfig."""
from __future__ import annotations

from src.config import AppConfig


def test_defaults():
    cfg = AppConfig()
    assert cfg.ollama_model == "gemma4:e2b"
    assert cfg.ollama_num_ctx == 12288
    assert cfg.scan_interval_hours == 4.0
    assert cfg.run_once is False


def test_from_env_parses_overrides(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "gemma4:e4b")
    monkeypatch.setenv("OLLAMA_NUM_CTX", "4096")
    monkeypatch.setenv("RUN_ONCE", "true")
    monkeypatch.setenv("SCAN_INTERVAL_HOURS", "2.5")
    monkeypatch.setenv("SCAN_SP500", "false")

    cfg = AppConfig.from_env(load_dotenv_file=False)
    assert cfg.ollama_model == "gemma4:e4b"
    assert cfg.ollama_num_ctx == 4096
    assert cfg.run_once is True
    assert cfg.scan_interval_hours == 2.5
    assert cfg.scan_sp500 is False


def test_from_env_invalid_numbers_fall_back(monkeypatch):
    monkeypatch.setenv("OLLAMA_NUM_CTX", "not-an-int")
    monkeypatch.setenv("SCAN_INTERVAL_HOURS", "xyz")

    cfg = AppConfig.from_env(load_dotenv_file=False)
    assert cfg.ollama_num_ctx == 12288
    assert cfg.scan_interval_hours == 4.0
