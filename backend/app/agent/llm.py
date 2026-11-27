from __future__ import annotations

import asyncio
import json
import logging
import re
from functools import lru_cache
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, Field

from ..config import settings
from .tools import MODELS

logger = logging.getLogger("munim.llm")

_MAX_RETRIES = 2
_RETRY_DELAY = 1.0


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


def _strip_thinking(content: str) -> str:
    """Strip <think>...</think> reasoning blocks from thinking models (DeepSeek-R1, QwQ, etc.)."""
    cleaned = re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()
    cleaned = re.sub(r"^.*?<\/think>", "", cleaned, flags=re.S).strip()
    return cleaned


def _to_decision(content: str) -> Decision | None:
    content = _strip_thinking(content.strip())
    data = _json_object(content)
    if isinstance(data, dict):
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

    # If the model replied with natural conversational prose or malformed json with reply:
    if content:
        m_rep = re.search(r'"(?:reply|message)"\s*:\s*"([^"]+)"', content)
        if m_rep:
            return Decision(reply=m_rep.group(1)[:600])
        clean_text = re.sub(r"```[a-zA-Z]*", "", content).replace("```", "").strip()
        if clean_text and '"tool"' not in clean_text:
            return Decision(reply=clean_text[:600])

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
            # Keep model loaded in memory permanently (-1 as integer or 60m duration)
            "keep_alive": -1,
            "options": {"temperature": 0.1, "num_predict": 300},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": message},
            ],
        }
        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(f"{self.base_url}/api/chat", json=payload)
                    response.raise_for_status()
                    content = response.json()["message"]["content"]
                return _to_decision(content)
            except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
                last_exc = exc
                if attempt < _MAX_RETRIES:
                    logger.warning(
                        "ollama attempt %d/%d failed (%s: %s); retrying in %.1fs",
                        attempt + 1, _MAX_RETRIES + 1, type(exc).__name__, exc, _RETRY_DELAY,
                    )
                    await asyncio.sleep(_RETRY_DELAY)
        logger.warning(
            "ollama request failed after %d attempts (%s: %s); falling back to no model",
            _MAX_RETRIES + 1, type(last_exc).__name__, last_exc,
        )
        return None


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
        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(
                        f"{self.base_url}/v1/chat/completions", json=payload
                    )
                    response.raise_for_status()
                    content = response.json()["choices"][0]["message"]["content"]
                return _to_decision(content)
            except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as exc:
                last_exc = exc
                if attempt < _MAX_RETRIES:
                    logger.warning(
                        "openai-compatible attempt %d/%d failed (%s: %s); retrying in %.1fs",
                        attempt + 1, _MAX_RETRIES + 1, type(exc).__name__, exc, _RETRY_DELAY,
                    )
                    await asyncio.sleep(_RETRY_DELAY)
        logger.warning(
            "openai-compatible request failed after %d attempts (%s: %s); falling back to no model",
            _MAX_RETRIES + 1, type(last_exc).__name__, last_exc,
        )
        return None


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


async def warm(timeout: float = 180.0) -> None:
    """Load the model before the first user message.

    A cold load of a local model can take longer than llm_timeout_s, so the
    first chat after every restart would time out and fall back to no model.
    Runs once at startup, best effort: if it fails, the first request just
    pays the load itself.
    """
    client = get_llm()
    if isinstance(client, NullClient):
        return
    try:
        if isinstance(client, OllamaClient):
            url = f"{client.base_url}/api/generate"
            payload = {
                "model": client.model,
                "prompt": "",
                "stream": False,
                "keep_alive": "30m",
                "options": {"num_predict": 1},
            }
        else:
            url = f"{client.base_url}/v1/chat/completions"
            payload = {
                "model": client.model,
                "max_tokens": 1,
                "messages": [{"role": "user", "content": "hi"}],
            }
        async with httpx.AsyncClient(timeout=timeout) as http:
            response = await http.post(url, json=payload)
            response.raise_for_status()
        logger.info("llm warm-up complete (model=%s)", client.model)
    except Exception as exc:  # noqa: BLE001 - warm-up must never block startup
        logger.warning(
            "llm warm-up failed (%s: %s); first request may pay the model load",
            type(exc).__name__,
            exc,
        )
