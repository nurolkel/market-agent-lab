"""Tests for the Scheduler: run-once, resilient loop, clean Ctrl+C."""
from __future__ import annotations

from pathlib import Path

from src.agent import CycleResult
from src.config import AppConfig
from src.runner import Scheduler


class RecordingAgent:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail

    def run_cycle(self) -> CycleResult:
        self.calls += 1
        if self.fail:
            raise RuntimeError("boom")
        return CycleResult(
            report_path=Path("x.md"),
            universe_size=1,
            priced=1,
            watchlist=1,
            opportunities=0,
            top_etfs=0,
        )


def test_run_once_invokes_agent_once():
    agent = RecordingAgent()
    Scheduler(AppConfig(run_once=True), agent).run()
    assert agent.calls == 1


def test_cycle_failure_does_not_propagate():
    agent = RecordingAgent(fail=True)
    Scheduler(AppConfig(run_once=True), agent).run()  # must not raise
    assert agent.calls == 1


def test_loop_exits_cleanly_on_keyboard_interrupt():
    agent = RecordingAgent()

    def sleeper(_seconds: float) -> None:
        raise KeyboardInterrupt

    Scheduler(
        AppConfig(run_once=False, scan_interval_hours=0.001),
        agent,
        sleep=sleeper,
    ).run()
    assert agent.calls == 1
