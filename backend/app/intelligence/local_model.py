"""Local Ollama client for running 100% free open-weights models in Docker.

Supported models:
- qwen2.5:1.5b-instruct: Ultra-fast, highly accurate JSON function/intent extraction in Hinglish/English.
- deepseek-r1:1.5b: Financial chain-of-thought and complex multi-variable reasoning.
"""
from __future__ import annotations

import json
import logging
from typing import Any
import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class LocalOllamaClient:
    """Client for local Ollama container running on Docker network (http://ollama:11434)."""

    def __init__(
        self,
        base_url: str | None = None,
        default_model: str | None = None,
        timeout_s: float = 60.0,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.llm_base_url or "http://ollama:11434").rstrip("/")
        self.default_model = default_model or settings.llm_model or "qwen2.5:1.5b-instruct"
        self.timeout_s = timeout_s

    async def extract_structured_intent(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        tools: list[dict] | None = None,
    ) -> dict[str, Any] | None:
        """Calls the local model requesting strict JSON output.
        
        Returns parsed JSON dict or None on failure.
        """
        target_model = model or self.default_model
        payload = {
            "model": target_model,
            "messages": messages,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0.0,
                "top_p": 0.1,
            },
        }

        url = f"{self.base_url}/api/chat"
        try:
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                res = await client.post(url, json=payload)
                if res.status_code != 200:
                    logger.warning("Local Ollama returned status %s: %s", res.status_code, res.text)
                    return None
                data = res.json()
                content = data.get("message", {}).get("content", "").strip()
                if not content:
                    return None
                return json.loads(content)
        except Exception as exc:
            logger.warning("Local Ollama call failed (%s): %s", target_model, exc)
            return None

    async def list_local_models(self) -> list[str]:
        """Lists available models currently downloaded in the local Ollama container."""
        url = f"{self.base_url}/api/tags"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    models = res.json().get("models", [])
                    return [m.get("name") for m in models if m.get("name")]
        except Exception as exc:
            logger.debug("Failed to list local models: %s", exc)
        return []

