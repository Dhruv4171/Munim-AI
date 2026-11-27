"""Hybrid Intent Router.

Routes user messages between Tier 1 (fast deterministic parser < 2ms) and
Tier 2 (local Ollama container running qwen2.5:1.5b / deepseek-r1:1.5b).
"""
from __future__ import annotations

import logging
from typing import Any

from app.agent.normalizer import normalize_input
from app.agent.parser import (
    parse_entry,
    plan_from_parsed,
    is_negative_intent,
    is_question_intent,
    is_hypothetical_intent,
)
from app.agent.context import Snapshot
from app.intelligence.local_model import LocalOllamaClient
from app.safety.grounding import verify_grounding
from app.safety.idempotency import check_and_set_idempotency

logger = logging.getLogger(__name__)


class IntentRouter:
    """Orchestrates Tier 1 and Tier 2 intent resolution with grounding and safety guards."""

    def __init__(self, local_client: LocalOllamaClient | None = None) -> None:
        self.local_client = local_client or LocalOllamaClient()

    async def route_and_resolve(
        self,
        raw_message: str,
        snapshot: Snapshot,
        history: list[dict[str, str]] | None = None,
        context_state: dict | None = None,
    ) -> dict[str, Any]:
        """Routes message to Tier 1 or Tier 2 and returns a validated execution plan.
        
        Returns:
            dict containing:
                "tier": "tier1" | "tier2"
                "tool": str | None
                "arguments": dict[str, Any]
                "reply": str | None
                "grounded": bool
        """
        # 1. Idempotency check
        user_id_str = str(snapshot.profile.id)
        if not check_and_set_idempotency(user_id_str, raw_message):
            return {
                "tier": "tier1",
                "tool": None,
                "arguments": {},
                "reply": "Main aapki request pehle hi process kar raha hoon...",
                "grounded": True,
            }

        # 2. Input normalization (colloquial numbers: 'dedh lakh', slang)
        normalized_text = normalize_input(raw_message)

        # 3. P0 Safety Guards: Negation, Question, Hypothetical
        if is_negative_intent(normalized_text):
            return {
                "tier": "tier1",
                "tool": None,
                "arguments": {},
                "reply": "Theek hai, ise record nahi kar raha hoon.",
                "grounded": True,
            }

        if is_hypothetical_intent(normalized_text):
            return {
                "tier": "tier1",
                "tool": None,
                "arguments": {},
                "reply": "Jab aap kharcha kar lein, tab batayein — main record kar dunga!",
                "grounded": True,
            }

        # 4. Tier 1: Fast Deterministic Parser (< 2ms)
        today = snapshot.profile.today()
        parsed = parse_entry(normalized_text, today)
        if parsed:
            plan = plan_from_parsed(parsed)
            if plan.tool:
                # Verify grounding
                is_grounded = verify_grounding(plan.tool, plan.arguments, raw_message, context_state)
                return {
                    "tier": "tier1",
                    "tool": plan.tool,
                    "arguments": plan.arguments,
                    "reply": plan.reply,
                    "grounded": is_grounded,
                }

        # 5. Tier 2: Local Ollama Docker Container Fallback
        chat_messages = [
            {"role": "system", "content": "You are Munim AI financial intent extractor. Return ONLY valid JSON with tool and arguments."},
            {"role": "user", "content": normalized_text},
        ]
        
        extracted = await self.local_client.extract_structured_intent(chat_messages)
        if extracted and isinstance(extracted, dict) and "tool" in extracted:
            tool_name = extracted.get("tool")
            args = extracted.get("arguments", {})
            is_grounded = verify_grounding(tool_name, args, raw_message, context_state)
            return {
                "tier": "tier2",
                "tool": tool_name if is_grounded else None,
                "arguments": args if is_grounded else {},
                "reply": extracted.get("reply"),
                "grounded": is_grounded,
            }

        # Conversational fallback
        return {
            "tier": "tier1",
            "tool": None,
            "arguments": {},
            "reply": "Main aapke kharche, budget aur savings track kar sakta hoon. Kuch record karna hai?",
            "grounded": True,
        }

