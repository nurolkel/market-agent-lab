"""Ollama health check and auto-start helper.

This module only touches the local Ollama server. It is kept separate from
``src/local_ai.py`` so the LLM client stays focused on the chat API.
"""
from __future__ import annotations

import subprocess
import time
from typing import Any, Callable

import requests


class OllamaLauncher:
    """Check whether Ollama is reachable and, if not, start it in the background."""

    def __init__(
        self,
        host: str,
        *,
        command: list[str] | None = None,
        poll_interval: float = 1.0,
        startup_timeout: float = 60.0,
        request_timeout: float = 5.0,
        _run: Callable[..., subprocess.Popen] = subprocess.Popen,
        _sleep: Callable[[float], None] = time.sleep,
        _print: Callable[[str], None] = print,
        _get: Callable[[str, float], Any] = requests.get,
        _now: Callable[[], float] = time.time,
    ) -> None:
        self.host = host.rstrip("/")
        self.command = command or ["ollama", "serve"]
        self.poll_interval = poll_interval
        self.startup_timeout = startup_timeout
        self.request_timeout = request_timeout
        self._run = _run
        self._sleep = _sleep
        self._print = _print
        self._get = _get
        self._now = _now

    def is_running(self) -> bool:
        """Return True if the Ollama server responds to ``/api/tags``."""
        try:
            response = self._get(f"{self.host}/api/tags", timeout=self.request_timeout)
            return response.status_code == 200
        except Exception:
            return False

    def ensure_running(self) -> bool:
        """Start Ollama if it is not already running; return True when ready."""
        if self.is_running():
            self._print("[ollama] Server is already running.")
            return True

        self._print("[ollama] Server not responding; starting 'ollama serve'...")
        try:
            self._run(
                self.command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except FileNotFoundError:
            self._print(
                "[ollama] ERROR: 'ollama' command not found. "
                "Install Ollama or start it manually."
            )
            return False
        except Exception as error:
            self._print(f"[ollama] ERROR: failed to start server: {error}")
            return False

        deadline = self._now() + self.startup_timeout
        while self._now() < deadline:
            if self.is_running():
                self._print("[ollama] Server is ready.")
                return True
            self._sleep(self.poll_interval)

        self._print(
            f"[ollama] ERROR: server did not become ready within "
            f"{self.startup_timeout}s."
        )
        return False
