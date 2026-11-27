from __future__ import annotations

import asyncio
import uuid
from datetime import date

from app.agent.context import Snapshot
from app.agent.loop import Plan, _ground, decide
from app.domain.models import Profile

TODAY = date(2026, 11, 21)


def _snapshot() -> Snapshot:
    profile = Profile(
        id=uuid.uuid4(),
        email="x@y.z",
        display_name=None,
        currency="INR",
        timezone="Asia/Kolkata",
        week_starts_on=1,
        month_start_day=1,
        monthly_income_minor=None,
        onboarding_step="done",
        points_total=0,
    )
    return Snapshot(
        profile=profile,
        categories=["Groceries", "Entertainment"],
        accounts=["Cash", "Bank"],
        goals=[],
    )


def test_ungrounded_write_is_dropped():
    """The model answering "tell me a joke" with a fabricated expense."""
    hallucinated = Plan(
        "propose_transaction",
        {"type": "expense", "amount": 200, "category": "Entertainment"},
        source="llm",
    )
    grounded = _ground(hallucinated, "tell me a joke")
    assert grounded.tool is None
    assert grounded.reply is not None
    assert "How much" in grounded.reply


def test_write_with_a_number_in_the_message_is_kept():
    plan = Plan(
        "propose_transaction",
        {"type": "expense", "amount": 450, "category": "Groceries"},
        source="llm",
    )
    assert _ground(plan, "I paid for lunch, it was ₹450 at the cafe").tool == "propose_transaction"
    assert _ground(plan, "spent 450 on groceries").tool == "propose_transaction"
    assert _ground(plan, "spent 2k on dinner").tool == "propose_transaction"


def test_goal_and_budget_asks_are_specific():
    goal = _ground(Plan("propose_goal", {"name": "Trip"}, source="llm"), "let's set a goal")
    assert goal.tool is None
    assert "target" in goal.reply.lower()

    budget = _ground(
        Plan("propose_budget", {"category": "Groceries"}, source="llm"), "budget for groceries"
    )
    assert budget.tool is None
    assert "budget" in budget.reply.lower()


def test_advice_question_gets_a_refusal_not_an_amount_prompt():
    """"Should I buy a laptop?" must not be answered with "How much?"."""
    plan = Plan(
        "propose_goal_contribution",
        {"goal": "Laptop", "amount": 200},
        source="llm",
    )
    out = _ground(plan, "I want to buy a laptop next year, is that a good idea?")
    assert out.tool is None
    assert "can't advise" in out.reply

    for question in (
        "should I buy a new phone?",
        "can I afford a car",
        "is it worth it to switch jobs",
        "do you think I should get insurance",
    ):
        got = _ground(Plan("propose_goal", {"name": "X"}, source="llm"), question)
        assert got.tool is None, question
        assert "can't advise" in got.reply, question


def test_half_written_entry_still_asks_for_the_amount():
    out = _ground(
        Plan("propose_transaction", {"type": "expense", "amount": 1}, source="llm"),
        "spent on partying",
    )
    assert out.tool is None
    assert "How much" in out.reply


def test_reads_and_replies_pass_through_untouched():
    read = Plan("get_dashboard", {"period": "this_month"}, source="llm")
    assert _ground(read, "tell me a joke") is read

    reply = Plan(reply="Here's a joke.", source="llm")
    assert _ground(reply, "tell me a joke") is reply


def test_decide_never_calls_the_model_for_rule_matchable_text(monkeypatch):
    """A message the rules handle must not cost a model request."""
    called = []

    class ExplodingClient:
        name = "boom"

        async def decide(self, system, message):  # pragma: no cover - must not run
            called.append(message)
            raise AssertionError("model should not be called")

    import app.agent.loop as loop_module

    monkeypatch.setattr(loop_module, "get_llm", lambda: ExplodingClient())

    plan = asyncio.run(decide("spent 450 on groceries at dmart", _snapshot()))
    assert plan.source == "rule"
    assert plan.tool == "propose_transaction"
    assert called == []
