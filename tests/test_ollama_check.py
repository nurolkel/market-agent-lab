"""Tests for Ollama launcher (offline, no real subprocess)."""
from __future__ import annotations

from types import SimpleNamespace

from src.ollama_check import OllamaLauncher


def _make_launcher(
    *,
    running: bool = False,
    command: list[str] | None = None,
    poll_count: int = 0,
    run_exception: Exception | None = None,
    startup_timeout: float = 1.0,
) -> tuple[OllamaLauncher, list[str]]:
    """Build a launcher with injected fakes and a log of printed lines."""
    printed: list[str] = []
    clock = [0.0]
    get_calls = {"n": 0}

    def fake_get(url: str, timeout: float):
        call = get_calls["n"]
        get_calls["n"] += 1
        if running:
            return SimpleNamespace(status_code=200)
        if call == poll_count:
            return SimpleNamespace(status_code=200)
        return SimpleNamespace(status_code=500)

    def fake_run(*args, **kwargs):
        if run_exception is not None:
            raise run_exception
        return SimpleNamespace(args=args)

    def fake_sleep(duration: float) -> None:
        clock[0] += duration

    launcher = OllamaLauncher(
        "http://localhost:11434",
        command=command or ["ollama", "serve"],
        poll_interval=0.1,
        startup_timeout=startup_timeout,
        _run=fake_run,
        _sleep=fake_sleep,
        _print=printed.append,
        _get=fake_get,
        _now=lambda: clock[0],
    )
    return launcher, printed


def test_ensure_running_when_already_running():
    launcher, printed = _make_launcher(running=True)
    assert launcher.ensure_running() is True
    assert any("already running" in line for line in printed)


def test_ensure_running_starts_server_and_waits():
    launcher, printed = _make_launcher(poll_count=1)
    assert launcher.ensure_running() is True
    assert any("Server is ready" in line for line in printed)


def test_ensure_running_command_not_found():
    launcher, printed = _make_launcher(run_exception=FileNotFoundError("ollama"), poll_count=999)
    assert launcher.ensure_running() is False
    assert any("command not found" in line for line in printed)


def test_ensure_running_generic_startup_error():
    launcher, printed = _make_launcher(run_exception=RuntimeError("boom"), poll_count=999)
    assert launcher.ensure_running() is False
    assert any("failed to start server" in line for line in printed)


def test_ensure_running_timeout():
    launcher, printed = _make_launcher(poll_count=999, startup_timeout=0.25)
    assert launcher.ensure_running() is False
    assert any("did not become ready" in line for line in printed)


def test_is_running_uses_api_tags():
    called: list[tuple[str, float]] = []

    def fake_get(url: str, timeout: float):
        called.append((url, timeout))
        return SimpleNamespace(status_code=200)

    launcher = OllamaLauncher(
        "http://localhost:11434",
        _get=fake_get,
        _print=lambda _line: None,
    )
    assert launcher.is_running() is True
    assert called == [("http://localhost:11434/api/tags", 5.0)]


def test_is_running_returns_false_on_exception():
    def fake_get(_url: str, _timeout: float):
        raise ConnectionError("refused")

    launcher = OllamaLauncher(
        "http://localhost:11434",
        _get=fake_get,
        _print=lambda _line: None,
    )
    assert launcher.is_running() is False
