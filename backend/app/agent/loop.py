from __future__ import annotations

import logging
from dataclasses import dataclass, field

from ..domain.money import rupees_to_paise
from . import cards
from .context import Snapshot
from .llm import get_llm
from .parser import Parsed, parse_entry, parse_query
from .prompts import system_prompt
from .tools import (
    Ctx,
    ToolError,
    ToolResult,
    WRITE_TOOLS,
    propose,
    run_read,
    validate_args,
)

logger = logging.getLogger("munim.agent")


@dataclass
class Plan:
    tool: str | None = None
    arguments: dict = field(default_factory=dict)
    reply: str | None = None
    source: str = "none"  # rule | llm | none


def plan_from_parsed(parsed: Parsed) -> Plan:
    amount = parsed.amount_minor / 100
    when = parsed.txn_date.isoformat() if parsed.txn_date else None

    if parsed.kind in ("expense", "income"):
        return Plan(
            "propose_transaction",
            {
                "type": parsed.kind,
                "amount": amount,
                "category": parsed.category,
                "account": parsed.account,
                "payee": parsed.payee,
                "note": parsed.note,
                "date": when,
            },
            source="rule",
        )
    if parsed.kind == "transfer":
        return Plan(
            "propose_transaction",
            {
                "type": "transfer",
                "amount": amount,
                "account": parsed.account,
                "to_account": parsed.to_account,
                "note": parsed.note,
                "date": when,
            },
            source="rule",
        )
    if parsed.kind == "goal_contribution":
        return Plan(
            "propose_goal_contribution",
            {"goal": parsed.goal, "amount": amount, "date": when},
            source="rule",
        )
    if parsed.kind == "goal_create":
        return Plan(
            "propose_goal",
            {
                "name": (parsed.goal or "Savings Goal").title(),
                "target_amount": parsed.amount_minor / 100,
            },
            source="rule",
        )
    return Plan()


async def decide(text: str, snapshot: Snapshot, *, allow_llm: bool = True) -> Plan:
    """Rule parser first; the model only sees what the rules could not parse."""
    # 1. Transaction and goal entries (proposals)
    parsed = parse_entry(text, snapshot.profile.today())
    if parsed is not None:
        return plan_from_parsed(parsed)

    # 2. Common queries without needing any model
    query = parse_query(text)
    if query is not None:
        tool, args = query
        return Plan(tool, args, source="rule")

    if not allow_llm:
        return Plan()

    client = get_llm()
    decision = await client.decide(system_prompt(snapshot), text)
    if decision is None:
        return Plan()
    return Plan(decision.tool, decision.arguments, decision.reply, source="llm")


async def execute(ctx: Ctx, plan: Plan) -> ToolResult:
    if plan.tool == "guide_goal":
        return ToolResult(
            [cards.quick_replies(["save 30000 for Goa trip", "save 50000 for Emergency Fund", "save 20000 for Laptop"])],
            "Tell me what you're saving for and how much! For example: “save 30000 for Goa trip” or tap one below:",
            None,
        )
    if plan.tool == "guide_expense":
        return ToolResult(
            [cards.quick_replies(["spent 450 on groceries at dmart", "sabzi 200", "chai 50", "petrol 1500"])],
            "Tell me what you spent! For example: “spent 450 on groceries at dmart”, “sabzi 200”, or tap one below:",
            None,
        )
    if plan.tool == "ask_amount":
        category = plan.arguments.get("category")
        detail = plan.arguments.get("detail")
        target = detail or (category.lower() if category else "that")
        summary = f"How much did you spend on {target}? Tell me the amount:"
        chips = [f"spent 500 on {target}", f"spent 1000 on {target}", f"spent 2000 on {target}", f"spent 5000 on {target}"]
        return ToolResult(
            [cards.quick_replies(chips)],
            summary,
            None,
        )
    if plan.tool == "ask_income_amount":
        return ToolResult(
            [cards.quick_replies(["salary aaya 50000", "received 25000", "received 10000"])],
            "How much income did you receive?",
            None,
        )

    if not plan.tool:
        text = plan.reply or (
            "I can log expenses, show your dashboard and track goals. "
            "Try “spent 200 on tea”."
        )
        chips = [] if plan.reply else ["Add an expense", "Show dashboard", "My goals"]
        extra = [cards.quick_replies(chips)] if chips else []
        return ToolResult(extra, text, None)

    try:
        args = validate_args(plan.tool, plan.arguments)
        if plan.tool in WRITE_TOOLS:
            return await propose(ctx, plan.tool, args)
        return await run_read(ctx, plan.tool, args)
    except ToolError as exc:
        logger.info("tool error in %s: %s", plan.tool, exc)
        return ToolResult(
            [cards.quick_replies(["Add an expense", "Show dashboard", "My goals"])],
            f"I couldn't do that: {exc}",
            plan.tool,
        )
    except Exception:
        logger.exception("tool failed: %s", plan.tool)
        return ToolResult(
            [], "Something went wrong on my side. Nothing was saved.", plan.tool
        )
