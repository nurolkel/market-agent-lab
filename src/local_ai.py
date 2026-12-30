"""Concrete :class:`LLMClient` that talks to a local Ollama server."""
from __future__ import annotations

import requests

from src.config import AppConfig


class OllamaClient:
    """Calls Ollama's ``/api/chat`` endpoint using settings from ``AppConfig``.

    ``num_ctx`` is set explicitly: the default Ollama context (~4096 tokens) was
    truncating the larger prompt, which is why earlier runs ignored part of the
    watchlist.
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        response = requests.post(
            f"{self._config.ollama_host}/api/chat",
            json={
                "model": self._config.ollama_model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "stream": False,
                "options": {
                    "num_ctx": self._config.ollama_num_ctx,
                    "num_predict": self._config.ollama_num_predict,
                    "temperature": self._config.ollama_temperature,
                },
            },
            timeout=self._config.ollama_timeout,
        )
        response.raise_for_status()
        return response.json()["message"]["content"]
