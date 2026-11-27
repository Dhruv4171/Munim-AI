"""Grounding verification for AI tool calls.

Ensures that financial mutations proposed by Tier 2 (LLM) are grounded in
the user's explicit text or conversational context, preventing hallucinated writes.
"""
from __future__ import annotations

import re
from typing import Any

_NUMBER_PATTERN = re.compile(r"\b\d+(?:[.,]\d+)?\b")


def verify_grounding(tool_name: str, arguments: dict[str, Any], user_message: str, context: dict | None = None) -> bool:
    """Verifies that a write tool's parameters are grounded in the user prompt or active context.
    
    Returns True if grounded, False if hallucinated/ungrounded.
    """
    # Read-only and conversational tools are always safe
    if not tool_name.startswith("propose_") and tool_name not in ("set_salary_budget",):
        return True

    clean_msg = user_message.lower().strip()

    # If the user message is pure small talk or greetings, reject writes immediately
    if re.fullmatch(r"(hello|hi|hey|hlo|namaste|kya hal hai|kaise ho|what can you do)[\s!?.]*", clean_msg):
        return False

    # For transaction, budget, or goal writes, an amount is required
    amount = arguments.get("amount") or arguments.get("target_amount") or arguments.get("salary") or arguments.get("spending_budget")
    if amount is not None:
        # Check if any numeric representation appears in the user message or context
        msg_numbers = _NUMBER_PATTERN.findall(user_message)
        if not msg_numbers:
            # Check for colloquial numbers in text (e.g., hazar, lakh, sau, dedh, dhai)
            has_colloquial = bool(re.search(r"\b(sau|hazar|hazaarr|lakh|crore|k|dedh|dhai)\b", clean_msg))
            if not has_colloquial:
                # If there's an active context buffer with amount, allow follow-up
                if context and context.get("last_amount") is not None:
                    return True
                return False

    return True

