"""Offline checks that the configured Ollama model tag reaches the chat API."""
from unittest.mock import Mock

from src.config import AppConfig
from src.local_ai import OllamaClient


def test_generate_uses_selected_model(monkeypatch):
    response = Mock()
    response.json.return_value = {"message": {"content": "Portfolio analysis"}}
    post = Mock(return_value=response)
    monkeypatch.setattr("src.local_ai.requests.post", post)
    config = AppConfig(ollama_model="gemma4:e4b")

    assert OllamaClient(config).generate("system", "portfolio") == "Portfolio analysis"

    payload = post.call_args.kwargs["json"]
    assert payload["model"] == "gemma4:e4b"
    assert payload["messages"][1]["content"] == "portfolio"
    assert payload["options"]["num_ctx"] == config.ollama_num_ctx
    assert payload["options"]["num_predict"] == config.ollama_num_predict
    response.raise_for_status.assert_called_once()
