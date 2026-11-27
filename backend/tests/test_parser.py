from __future__ import annotations

from datetime import date, timedelta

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


def test_read_questions_win_over_missing_amount():
    """A question containing "spend" is not an incomplete expense entry.

    Regression: the ask_amount branch used to run before the read patterns,
    so "where did I spend the most?" prompted for an amount instead of
    showing the category breakdown.
    """
    q = parse_query("where did I spend the most money?")
    assert q is not None
    assert q[0] == "get_spending_by_category"

    assert parse_query("how much did I spend this month?")[0] == "get_spending_by_category"
    assert parse_query("biggest expense this week")[0] == "get_spending_by_category"

    # ...while a genuine entry with no amount still asks back
    ask = parse_query("spent on partying")
    assert ask is not None
    assert ask[0] == "ask_amount"
    assert ask[1]["detail"] == "partying"


def test_salary_and_spending_budget_parsing():
    # User saying "I can spend only 15000 of my salary" must configure spending limit, NOT log income!
    p1 = parse_entry("I can spend only 15000 of my salary", TODAY)
    assert p1 is not None
    assert p1.kind == "salary_budget_setup"
    plan1 = plan_from_parsed(p1)
    assert plan1.tool == "set_salary_budget"
    assert plan1.arguments["spending_budget"] == 15000.0

    p2 = parse_entry("spend only 20000 of my salary", TODAY)
    assert p2 is not None
    assert p2.kind == "salary_budget_setup"
    assert plan_from_parsed(p2).arguments["spending_budget"] == 20000.0

    p3 = parse_entry("can spend 25000", TODAY)
    assert p3 is not None
    assert p3.kind == "salary_budget_setup"
    assert plan_from_parsed(p3).arguments["spending_budget"] == 25000.0

    p4 = parse_entry("salary 50000, spend 30000", TODAY)
    assert p4 is not None
    plan4 = plan_from_parsed(p4)
    assert plan4.arguments["salary"] == 50000.0
    assert plan4.arguments["spending_budget"] == 30000.0

    p5 = parse_entry("spend 60%", TODAY)
    assert p5 is not None
    assert plan_from_parsed(p5).arguments["spending_percent"] == 60.0

    p6 = parse_entry("my salary is 50000", TODAY)
    assert p6 is not None
    assert plan_from_parsed(p6).arguments["salary"] == 50000.0

    p7 = parse_entry("My monthly salary is 50000 and set my spending limit to 20000", TODAY)
    assert p7 is not None
    plan7 = plan_from_parsed(p7)
    assert plan7.tool == "set_salary_budget"
    assert plan7.arguments["salary"] == 50000.0
    assert plan7.arguments["spending_budget"] == 20000.0

    p8 = parse_entry("Salary 50000 hai aur budget 20000", TODAY)
    assert p8 is not None
    plan8 = plan_from_parsed(p8)
    assert plan8.arguments["salary"] == 50000.0
    assert plan8.arguments["spending_budget"] == 20000.0


def test_natural_hinglish_expense_variations():
    # 1. "Aaj 200 ki chai pi"
    p1 = parse_entry("Aaj 200 ki chai pi", TODAY)
    assert p1 is not None
    assert p1.kind == "expense"
    assert p1.amount_minor == 20000
    assert p1.category == "Dining"
    assert p1.txn_date == TODAY

    # 2. "Chai pe 200 uda diye"
    p2 = parse_entry("Chai pe 200 uda diye", TODAY)
    assert p2 is not None
    assert p2.kind == "expense"
    assert p2.amount_minor == 20000
    assert p2.category == "Dining"

    # 3. "200 chai ke liye gaye"
    p3 = parse_entry("200 chai ke liye gaye", TODAY)
    assert p3 is not None
    assert p3.kind == "expense"
    assert p3.amount_minor == 20000
    assert p3.category == "Dining"

    # 4. "Kal 500 petrol bharwaya"
    p4 = parse_entry("Kal 500 petrol bharwaya", TODAY)
    assert p4 is not None
    assert p4.kind == "expense"
    assert p4.amount_minor == 50000
    assert p4.category == "Transport"
    assert p4.txn_date == YESTERDAY

    # 5. "Bhai 300 aur kharch ho gaye"
    p5 = parse_entry("Bhai 300 aur kharch ho gaye", TODAY)
    assert p5 is not None
    assert p5.kind == "expense"
    assert p5.amount_minor == 30000


def test_safety_negation_guards():
    # User saying "Don't record 200 for chai" MUST NEVER create a transaction
    p1 = parse_entry("Don't record 200 for chai", TODAY)
    assert p1 is not None
    assert p1.kind == "negation_guard"
    plan1 = plan_from_parsed(p1)
    assert plan1.tool is None
    assert "nahi kiya" in plan1.reply.lower()

    # "500 petrol add mat karna"
    p2 = parse_entry("500 petrol add mat karna", TODAY)
    assert p2 is not None
    assert p2.kind == "negation_guard"
    plan2 = plan_from_parsed(p2)
    assert plan2.tool is None

    # "Don't add ₹500 to my expenses"
    p3 = parse_entry("Don't add ₹500 to my expenses", TODAY)
    assert p3 is not None
    assert p3.kind == "negation_guard"
    assert plan_from_parsed(p3).tool is None

    # "Chai ka 200 mat jodna"
    p4 = parse_entry("Chai ka 200 mat jodna", TODAY)
    assert p4 is not None
    assert p4.kind == "negation_guard"
    assert plan_from_parsed(p4).tool is None


def test_safety_hypothetical_guards():
    # "I might spend 500 tomorrow" MUST NOT create transaction
    p1 = parse_entry("I might spend 500 tomorrow", TODAY)
    assert p1 is not None
    assert p1.kind == "hypothetical_guard"
    plan1 = plan_from_parsed(p1)
    assert plan1.tool is None
    assert "sach me kar lein" in plan1.reply.lower() or "record karunga" in plan1.reply.lower()

    # "Soch raha hoon 500 ka petrol bharwa loon"
    p2 = parse_entry("Soch raha hoon 500 ka petrol bharwa loon", TODAY)
    assert p2 is not None
    assert p2.kind == "hypothetical_guard"
    assert plan_from_parsed(p2).tool is None


def test_safety_question_guards():
    # "Kal 500 petrol bharwaya tha kya?" is a question, MUST NOT be an entry
    p1 = parse_entry("Kal 500 petrol bharwaya tha kya?", TODAY)
    assert p1 is None

    # It MUST be parsed by parse_query as a transaction history lookup!
    q1 = parse_query("Kal 500 petrol bharwaya tha kya?")
    assert q1 is not None
    assert q1[0] == "list_transactions"
    assert q1[1]["min_amount"] == 500.0
    assert q1[1]["max_amount"] == 500.0

    # "Why did I spend ₹500?" is a question
    p2 = parse_entry("Why did I spend ₹500?", TODAY)
    assert p2 is None
    q2 = parse_query("Why did I spend ₹500?")
    assert q2 is not None
    assert q2[0] == "list_transactions"
    assert q2[1]["min_amount"] == 500.0

    # "Did I spend 500 on chai?"
    p3 = parse_entry("Did I spend 500 on chai?", TODAY)
    assert p3 is None
    q3 = parse_query("Did I spend 500 on chai?")
    assert q3 is not None
    assert q3[0] == "list_transactions"


def test_hedged_ambiguous_spending():
    # "I think I spent around 200 on chai" -> confidence < 0.95 and is_ambiguous
    p = parse_entry("I think I spent around 200 on chai", TODAY)
    assert p is not None
    assert p.is_ambiguous is True
    assert p.confidence < 0.95
    plan = plan_from_parsed(p)
    # MUST ask for user confirmation, NOT write blindly!
    assert plan.tool is None
    assert "Kya main ise record kar doon?" in plan.reply



