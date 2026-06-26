"""Scheduling: run a single cycle or loop indefinitely until interrupted."""
from __future__ import annotations

import time
from datetime import datetime
from typing import Callable

from src.agent import ResearchAgent
from src.config import AppConfig


class Scheduler:
    """Drives :class:`ResearchAgent` once or on a repeating interval.

    Each cycle is wrapped in try/except so a transient failure (e.g. a network
    blip) logs and the loop keeps going. ``KeyboardInterrupt`` (Ctrl+C) exits
    cleanly, even mid-cycle, because it is not an ``Exception`` subclass.
    """

    def __init__(
        self,
        config: AppConfig,
        agent: ResearchAgent,
        *,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._config = config
        self._agent = agent
        self._sleep = sleep

    def run(self) -> None:
        if self._config.run_once:
            self._run_one()
            return

        interval_seconds = max(1.0, self._config.scan_interval_hours * 3600.0)
        print(
            f"[runner] Continuous mode; interval {self._config.scan_interval_hours}h. "
            "Press Ctrl+C to stop."
        )
        try:
            while True:
                self._run_one()
                print(f"[runner] Sleeping {self._config.scan_interval_hours}h until next cycle...")
                self._sleep(interval_seconds)
        except KeyboardInterrupt:
            print("\n[runner] Stopped by user. Goodbye.")

    def _run_one(self) -> None:
        start = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[runner] Cycle start {start}")
        try:
            result = self._agent.run_cycle()
            print(
                f"[runner] Cycle done -> {result.report_path} "
                f"(universe={result.universe_size}, priced={result.priced}, "
                f"watchlist={result.watchlist}, opps={result.opportunities}, "
                f"etfs={result.top_etfs})"
            )
        except Exception as error:  # keep the loop alive
            print(f"[runner] Cycle failed: {error!r} (continuing)")
