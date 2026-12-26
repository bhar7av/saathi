"""Local-first LLM client: Ollama first, OpenAI-compatible cloud fallback."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from .config import Settings

PROVIDER_LABELS = {"ollama": "local", "openai": "cloud"}


def parse_json_object(content: str | None) -> dict[str, Any] | None:
    if not content:
        return None
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    return data if isinstance(data, dict) else None


class LLMService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.mode = settings.llm_provider.lower()
        self.last_error: str | None = None
        self.last_provider: str | None = None

    def _order(self) -> list[str]:
        if self.mode == "fallback":
            return []
        if self.mode == "ollama":
            return ["ollama"]
        if self.mode == "openai":
            return ["openai"] if self.settings.openai_api_key else []
        order = ["ollama"]
        if self.settings.openai_api_key:
            order.append("openai")
        return order

    def _ollama(self, messages: list[dict[str, str]], temperature: float) -> str:
        payload = {
            "model": self.settings.ollama_chat_model,
            "messages": messages,
            "stream": False,
            "format": "json",
            "options": {"temperature": temperature},
        }
        with httpx.Client(timeout=self.settings.request_timeout) as client:
            response = client.post(
                f"{self.settings.ollama_url.rstrip('/')}/api/chat", json=payload
            )
            response.raise_for_status()
            data = response.json()
        content = data.get("message", {}).get("content")
        if not content:
            raise RuntimeError("Ollama returned an empty response")
        return content

    def _openai(self, messages: list[dict[str, str]], temperature: float) -> str:
        api_key = self.settings.openai_api_key
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        url = f"{self.settings.openai_base_url.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}"}
        payload: dict[str, Any] = {
            "model": self.settings.openai_model,
            "messages": messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
        with httpx.Client(timeout=self.settings.request_timeout) as client:
            response = client.post(url, headers=headers, json=payload)
            if response.status_code in (400, 422):
                # Some OpenAI-compatible providers reject response_format.
                payload.pop("response_format", None)
                response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
        content = data["choices"][0]["message"]["content"]
        if not content:
            raise RuntimeError("Cloud model returned an empty response")
        return content

    def complete_json(
        self, messages: list[dict[str, str]], temperature: float = 0.2
    ) -> tuple[str | None, str | None]:
        """Return (raw_content, provider_label). Falls back from local to cloud."""
        for provider in self._order():
            try:
                if provider == "ollama":
                    content = self._ollama(messages, temperature)
                else:
                    content = self._openai(messages, temperature)
                self.last_provider = provider
                self.last_error = None
                return content, PROVIDER_LABELS[provider]
            except Exception as exc:  # noqa: BLE001 - try the next provider
                self.last_error = f"{provider}: {exc}"
        return None, None

    def status(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "order": self._order(),
            "local_model": self.settings.ollama_chat_model,
            "cloud_model": self.settings.openai_model if self.settings.openai_api_key else None,
            "cloud_configured": bool(self.settings.openai_api_key),
            "last_provider": self.last_provider,
            "last_error": self.last_error,
        }
