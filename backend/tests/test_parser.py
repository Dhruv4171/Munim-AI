from __future__ import annotations

from datetime import date, timedelta
import pytest

from app.agent.loop import plan_from_parsed
from app.agent.parser import parse_entry, parse_query


TODAY = date(2026, 11, 21)
YESTERDAY = TODAY - timedelta(days=1)


def test_english_expense_with_payee():
    parsed = parse_entry("spent 450 on groceries at dmart", TODAY)
    assert parsed is not None
    assert parsed.kind == "expense"
    assert parsed.amount_minor == 45000  # ₹450 = 45000 paise
    assert parsed.category == "Groceries"
    assert parsed.payee == "dmart"
    assert parsed.txn_date == TODAY


def test_hinglish_expense_sabzi():
    parsed = parse_entry("sabzi 200", TODAY)
    assert parsed is not None
    assert parsed.kind == "expense"
    assert parsed.amount_minor == 20000  # ₹200 = 20000 paise
    assert parsed.category == "Groceries"


def test_hinglish_expense_with_yesterday_date():
    parsed = parse_entry("kal 1500 petrol", TODAY)
    assert parsed is not None
    assert parsed.kind == "expense"
    assert parsed.amount_minor == 150000
    assert parsed.category == "Transport"
    assert parsed.txn_date == YESTERDAY


def test_english_currency_symbol_and_k_suffix():
    p1 = parse_entry("spent ₹1,250 on clothes", TODAY)
    assert p1 is not None
    assert p1.amount_minor == 125000
    assert p1.category == "Shopping"

    p2 = parse_entry("spent 2.5k on dinner", TODAY)
    assert p2 is not None
    assert p2.amount_minor == 250000
    assert p2.category == "Dining"


def test_hinglish_income_salary_aaya():
    parsed = parse_entry("salary aaya 50000", TODAY)
    assert parsed is not None
    assert parsed.kind == "income"
    assert parsed.amount_minor == 5000000  # ₹50,000 = 5000000 paise
    assert parsed.category == "Salary"


def test_english_transfer_between_accounts():
    parsed = parse_entry("transfer 5000 from bank to cash", TODAY)
    assert parsed is not None
    assert parsed.kind == "transfer"
    assert parsed.amount_minor == 500000
    assert parsed.account == "bank"
    assert parsed.to_account == "cash"


def test_hinglish_transfer():
    parsed = parse_entry("transfer 1000 bank se cash mein", TODAY)
    assert parsed is not None
    assert parsed.kind == "transfer"
    assert parsed.amount_minor == 100000
    assert parsed.account == "bank"
    assert parsed.to_account == "cash"


def test_goal_contribution_english_and_hinglish():
    p1 = parse_entry("add 2000 into goa trip", TODAY)
    assert p1 is not None
    assert p1.kind == "goal_contribution"
    assert p1.amount_minor == 200000
    assert p1.goal.lower() == "goa trip"

    p2 = parse_entry("goa trip mein 2000 daal do", TODAY)
    assert p2 is not None
    assert p2.kind == "goal_contribution"
    assert p2.amount_minor == 200000
    assert p2.goal.lower() == "goa trip"

    p3 = parse_entry("put 1000 into Laptop", TODAY)
    assert p3 is not None
    assert p3.kind == "goal_contribution"
    assert p3.amount_minor == 100000
    assert p3.goal.lower() == "laptop"


def test_goal_creation():
    parsed = parse_entry("save 30000 for Goa trip by March", TODAY)
    assert parsed is not None
    assert parsed.kind == "goal_create"
    assert parsed.amount_minor == 3000000
    assert parsed.goal.lower() == "goa trip"

    plan = plan_from_parsed(parsed)
    assert plan.tool == "propose_goal"
    assert plan.arguments["name"] == "Goa Trip"
    assert plan.arguments["target_amount"] == 30000.0


def test_goal_withdrawal():
    parsed = parse_entry("withdraw 500 from goa trip", TODAY)
    assert parsed is not None
    assert parsed.kind == "goal_contribution"
    assert parsed.amount_minor == -50000
    assert parsed.goal.lower() == "goa trip"


def test_plan_from_parsed_generates_proposals_without_model():
    parsed = parse_entry("spent 300 on chai", TODAY)
    assert parsed is not None
    plan = plan_from_parsed(parsed)
    assert plan.source == "rule"
    assert plan.tool == "propose_transaction"
    assert plan.arguments["type"] == "expense"
    assert plan.arguments["amount"] == 300.0
    assert plan.arguments["category"] == "Dining"


def test_parse_query_read_intents():
    # Dashboard
    q1 = parse_query("Show dashboard")
    assert q1 is not None
    assert q1[0] == "get_dashboard"

    q2 = parse_query("how am I doing this week?")
    assert q2 is not None
    assert q2[0] == "get_dashboard"
    assert q2[1]["period"] == "this_week"

    # Goals
    q3 = parse_query("my goals")
    assert q3 is not None
    assert q3[0] == "get_goals"

    # Spending
    q4 = parse_query("where did my money go?")
    assert q4 is not None
    assert q4[0] == "get_spending_by_category"

    # Savings
    q5 = parse_query("how much did I save this month?")
    assert q5 is not None
    assert q5[0] == "get_savings_summary"

    # Balances
    q6 = parse_query("account balances")
    assert q6 is not None
    assert q6[0] == "get_account_balances"

    # Missing amount
    q7 = parse_query("I spend some amount on partying")
    assert q7 is not None
    assert q7[0] == "ask_amount"
    assert q7[1]["detail"] == "partying"
    assert q7[1]["category"] == "Entertainment"

    # Bare numbers
    p_bare = parse_entry("1500", TODAY)
    assert p_bare is not None
    assert p_bare.amount_minor == 150000

    # Unknown
    assert parse_query("tell me a joke") is None

