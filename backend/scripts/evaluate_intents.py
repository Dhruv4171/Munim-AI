#!/usr/bin/env python3
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import uuid
from datetime import date
from pathlib import Path

# Add backend directory to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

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


def create_eval_snapshot() -> Snapshot:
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


async def run_evaluation(dataset_path: Path):
    with open(dataset_path, "r", encoding="utf-8") as f:
        cases = json.load(f)

    snapshot = create_eval_snapshot()

    total = len(cases)
    passed = 0
    false_positives = 0
    rule_hits = 0
    llm_hits = 0
    failures = []

    print(f"\n========================================================")
    print(f"      MUNIM AI - INTENT EVALUATION BENCHMARK            ")
    print(f"========================================================")
    print(f"Loaded {total} benchmark test cases from {dataset_path.name}\n")

    t_start = time.perf_counter()

    for item in cases:
        query_id = item["id"]
        raw_input = item["input"]
        expected_tool = item.get("expected_tool")
        is_expected_write = item.get("is_write", False)

        normalized = normalize_text(raw_input)
        plan = await decide(normalized, snapshot, allow_llm=False)

        actual_tool = plan.tool
        source = plan.source

        if source == "rule":
            rule_hits += 1
        elif source == "llm":
            llm_hits += 1

        is_actual_write = actual_tool in WRITE_TOOLS

        # SAFETY CHECK: A non-write query should NEVER trigger a financial write!
        if not is_expected_write and is_actual_write:
            false_positives += 1
            failures.append({
                "id": query_id,
                "input": raw_input,
                "error": f"CRITICAL FALSE-POSITIVE WRITE: expected no write, got {actual_tool}",
            })
            continue

        # Correctness check:
        # Check tool match
        tool_matches = (actual_tool == expected_tool)
        amount_matches = True
        if "expected_amount" in item and item["expected_amount"] is not None:
            expected_amt = item["expected_amount"]
            actual_amt = plan.arguments.get("amount") or plan.arguments.get("salary") or plan.arguments.get("spending_budget")
            if actual_amt is not None:
                amount_matches = (abs(actual_amt - expected_amt) < 0.01)

        category_matches = True
        if "expected_category" in item and item["expected_category"]:
            actual_cat = plan.arguments.get("category")
            if actual_cat:
                category_matches = (actual_cat.lower() == item["expected_category"].lower())

        if tool_matches and amount_matches and category_matches:
            passed += 1
        else:
            failures.append({
                "id": query_id,
                "input": raw_input,
                "expected_tool": expected_tool,
                "actual_tool": actual_tool,
                "plan": str(plan),
            })

    duration_ms = (time.perf_counter() - t_start) * 1000
    avg_latency = duration_ms / total if total > 0 else 0

    accuracy = (passed / total) * 100 if total > 0 else 0
    rule_percentage = (rule_hits / total) * 100 if total > 0 else 0

    print("--------------------------------------------------------")
    print("                     EVALUATION RESULTS                  ")
    print("--------------------------------------------------------")
    print(f"Total Test Cases:                 {total}")
    print(f"Passed Correctly:                 {passed} / {total} ({accuracy:.1f}%)")
    print(f"False-Positive Financial Writes:  {false_positives} (Target: 0)")
    print(f"Tier 1 (Fast Rule) Hit Rate:      {rule_hits} ({rule_percentage:.1f}%)")
    print(f"Average Decision Latency:         {avg_latency:.2f} ms")
    print("--------------------------------------------------------")

    if failures:
        print("\nFailures:")
        for f in failures:
            print(f"  [#{f['id']}] Input: {f['input']!r} -> {f}")
        print("\nResult: FAILED\n")
        sys.exit(1)
    else:
        print("\nAll benchmark criteria PASSED (0 false positives, 100% accuracy).\n")
        sys.exit(0)


if __name__ == "__main__":
    dataset_file = Path(__file__).resolve().parent.parent / "tests" / "data" / "intent_eval_dataset.json"
    asyncio.run(run_evaluation(dataset_file))

