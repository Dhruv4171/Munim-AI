from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, Field

from ..config import settings
from .tools import MODELS


class Decision(BaseModel):
    tool: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
    reply: str | None = None


class LLMClient(Protocol):
    name: str

    async def decide(self, system: str, message: str) -> Decision | None: ...


def _json_object(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _to_decision(content: str) -> Decision | None:
    data = _json_object(content)
    if not isinstance(data, dict):
        return None
    tool = data.get("tool") or data.get("name")
    arguments = data.get("arguments") or data.get("args") or {}
    reply = data.get("reply") or data.get("message")

    if tool:
        if tool not in MODELS:
            return Decision(reply="I can't do that yet.")
        return Decision(
            tool=str(tool),
            arguments=arguments if isinstance(arguments, dict) else {},
        )
    if reply:
        return Decision(reply=str(reply)[:600])
    return None


class NullClient:
    name = "none"

    async def decide(self, system: str, message: str) -> Decision | None:
        return None


class OllamaClient:
    """Local Ollama. Free, self-hosted, no data leaves the machine."""

    name = "ollama"

    def __init__(self, base_url: str, model: str, timeout: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def decide(self, system: str, message: str) -> Decision | None:
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.1, "num_predict": 300},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": message},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
                response.raise_for_status()
                content = response.json()["message"]["content"]
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            return None
        return _to_decision(content)


class OpenAICompatibleClient:
    """vLLM, llama.cpp server, LM Studio, or any OpenAI-compatible endpoint."""

    name = "openai_compatible"

    def __init__(self, base_url: str, model: str, timeout: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def decide(self, system: str, message: str) -> Decision | None:
        payload = {
            "model": self.model,
            "temperature": 0.1,
            "max_tokens": 300,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": message},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/v1/chat/completions", json=payload
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError):
            return None
        return _to_decision(content)


@lru_cache
def get_llm() -> LLMClient:
    provider = settings.llm_provider.lower()
    if provider == "ollama":
        return OllamaClient(
            settings.llm_base_url, settings.llm_model, settings.llm_timeout_s
        )
    if provider in ("openai_compatible", "vllm", "llamacpp", "lmstudio"):
        return OpenAICompatibleClient(
            settings.llm_base_url, settings.llm_model, settings.llm_timeout_s
        )
    return NullClient()
