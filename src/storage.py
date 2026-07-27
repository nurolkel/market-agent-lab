"""SQLite persistence for per-run metrics and report metadata.

Uses only the stdlib ``sqlite3`` module. Each run stores one row in ``runs`` and
one row per ticker in ``metrics``. The metrics row is stored as JSON so the schema
stays simple even as ``TickerMetrics`` grows.
"""
from __future__ import annotations

import json
import math
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from src.metrics import TickerMetrics


@dataclass
class StoredRun:
    """Row from the ``runs`` table."""

    run_id: int
    as_of: str
    mode: str
    report_path: str
    created_at: str


def _metrics_to_json(metrics: TickerMetrics) -> str:
    """Serialize metrics to JSON, converting NaN floats to ``None``."""
    data = metrics.as_dict()
    for key, value in data.items():
        if isinstance(value, float) and math.isnan(value):
            data[key] = None
    return json.dumps(data, indent=2)


class MetricsStore:
    """Store and query historical runs and their computed metrics."""

    def __init__(self, db_path: str = "data/market_agent.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def init_db(self) -> None:
        """Create tables if they do not exist."""
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    as_of TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    report_path TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    ticker TEXT NOT NULL,
                    data TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES runs(id)
                )
                """
            )

    def save_run(
        self,
        as_of: str,
        mode: str,
        report_path: str,
        metrics_by_ticker: dict[str, TickerMetrics],
    ) -> int:
        """Persist a run and its metrics; return the new run_id."""
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO runs (as_of, mode, report_path, created_at) VALUES (?, ?, ?, ?)",
                (as_of, mode, report_path, datetime.now().isoformat()),
            )
            run_id = cursor.lastrowid
            rows = [
                (run_id, ticker, _metrics_to_json(metrics))
                for ticker, metrics in metrics_by_ticker.items()
            ]
            conn.executemany(
                "INSERT INTO metrics (run_id, ticker, data) VALUES (?, ?, ?)",
                rows,
            )
            return int(run_id)

    def get_latest_metrics(self, ticker: str) -> dict[str, Any] | None:
        """Return the most recent metrics dict for ``ticker``, or None."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT m.data FROM metrics m
                JOIN runs r ON m.run_id = r.id
                WHERE m.ticker = ?
                ORDER BY r.created_at DESC
                LIMIT 1
                """,
                (ticker,),
            ).fetchone()
            if row is None:
                return None
            return json.loads(row[0])

    def get_runs(self, limit: int = 10) -> list[StoredRun]:
        """Return recent runs, newest first."""
        with self._connect() as conn:
            cursor = conn.execute(
                "SELECT id, as_of, mode, report_path, created_at FROM runs "
                "ORDER BY created_at DESC LIMIT ?",
                (limit,),
            )
            return [
                StoredRun(
                    run_id=row[0],
                    as_of=row[1],
                    mode=row[2],
                    report_path=row[3],
                    created_at=row[4],
                )
                for row in cursor.fetchall()
            ]

    def get_run_metrics(self, run_id: int) -> dict[str, dict[str, Any]]:
        """Return all metrics for a specific run."""
        with self._connect() as conn:
            cursor = conn.execute(
                "SELECT ticker, data FROM metrics WHERE run_id = ?",
                (run_id,),
            )
            return {row[0]: json.loads(row[1]) for row in cursor.fetchall()}
