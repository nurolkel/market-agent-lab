"""Concrete :class:`ReportSink` that writes reports to the filesystem."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable


class FileReportSink:
    """Writes a dated report plus a stable ``latest.md`` for easy syncing/scp."""

    def __init__(self, reports_dir: str = "reports", *, clock: Callable[[], datetime] = datetime.now) -> None:
        self._dir = Path(reports_dir)
        self._clock = clock

    def write(self, content: str) -> Path:
        self._dir.mkdir(parents=True, exist_ok=True)
        now = self._clock()
        dated_path = self._dir / f"market_report_{now.strftime('%Y_%m_%d')}.md"
        dated_path.write_text(content, encoding="utf-8")
        (self._dir / "latest.md").write_text(content, encoding="utf-8")
        return dated_path
