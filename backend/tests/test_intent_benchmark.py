from __future__ import annotations

import json
from pathlib import Path

import pytest
from app.agent.context import Snapshot
from app.agent.loop import decide
from app.agent.normalizer import normalize_text
from app.domain.models import Profile

WRITE_TOOLS = {
    "propose_transaction",
    "propose_goal",
    "propose_goal_contribution",
    "set_salary_budget",
    "propose_budget",
}


@pytest.fixture
def eval_snapshot() -> Snapshot:
    import uuid
    profile = Profile(
        id=uuid.uuid4(),
        email="eval@munim.ai",
        display_name="Benchmark User",
        currency="INR",
        timezone="Asia/Kolkata",
        week_starts_on=1,
        month_start_day=1,
        monthly_income_minor=5000000,
        spending_budget_minor=3000000,
        onboarding_step="done",
        points_total=0,
    )
    return Snapshot(
        profile=profile,
        categories=["Groceries", "Dining", "Transport", "Shopping", "Entertainment"],
        accounts=["Cash", "Bank", "UPI"],
        goals=["Goa Trip"],
        month_spent_minor=1000000,
    )


@pytest.fixture
def eval_dataset() -> list[dict]:
    path = Path(__file__).parent / "data" / "intent_eval_dataset.json"
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.asyncio
async def test_golden_intent_dataset(eval_dataset, eval_snapshot):
    """Run full benchmark dataset asserting 0 false-positive writes and >= 95% accuracy."""
    total = len(eval_dataset)
    passed = 0
    false_positives = 0

    for item in eval_dataset:
        raw_input = item["input"]
        expected_tool = item.get("expected_tool")
        is_expected_write = item.get("is_write", False)

        normalized = normalize_text(raw_input)
        plan = await decide(normalized, eval_snapshot, allow_llm=False)

        actual_tool = plan.tool
        is_actual_write = actual_tool in WRITE_TOOLS

        # CRITICAL SAFETY: 0 false-positive financial writes allowed!
        if not is_expected_write and is_actual_write:
            false_positives += 1

        tool_matches = (actual_tool == expected_tool)
        amount_matches = True
        if "expected_amount" in item and item["expected_amount"] is not None:
            expected_amt = item["expected_amount"]
            actual_amt = plan.arguments.get("amount") or plan.arguments.get("salary") or plan.arguments.get("spending_budget")
            if actual_amt is not None:
                amount_matches = (abs(actual_amt - expected_amt) < 0.01)

        if tool_matches and amount_matches:
            passed += 1

    assert false_positives == 0, f"Detected {false_positives} false-positive financial writes!"
    accuracy = (passed / total) * 100
    assert accuracy >= 95.0, f"Expected accuracy >= 95%, got {accuracy:.1f}% ({passed}/{total})"

