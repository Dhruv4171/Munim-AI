from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

from ..domain.categories import guess_category
from ..domain.money import rupees_to_paise

MAX_MINOR = 1_000_000_000  # ₹1 crore guard against parsing garbage

_CURRENCY = re.compile(r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d{1,2})?)", re.I)
_K_SUFFIX = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*k\b", re.I)
_NUMBER = re.compile(r"(?<![\d/:])(\d[\d,]*(?:\.\d{1,2})?)(?![\d/:])")

_DATE_WORDS = {"today": 0, "aaj": 0, "yesterday": -1, "kal": -1, "parso": -2}

_INCOME = re.compile(
    r"\b(salary|income|received|receive|aaya|aya|mila|credited|refund|cashback|interest)\b",
    re.I,
)
_EXPENSE = re.compile(
    r"\b(spent|spend|paid|pay|bought|buy|kharch|kharcha|kharach|diya|cost|gaya)\b", re.I
)
_TRANSFER = re.compile(r"\b(transfer|move|moved|bhej\w*|send)\b", re.I)
_WITHDRAW = re.compile(r"\b(withdraw|nikal\w*|remove|take out|wapis)\b", re.I)
_GOAL_HINT = re.compile(r"\b(goal|trip|fund|jama|daal\w*|contribute)\b", re.I)

_GOAL_VERB_TAIL = re.compile(
    r"\b(?:add|put|daal\w*|jama|contribute|save)\b.*?\b(?:mein|me|to|into|towards)\s+"
    r"(?P<goal>[a-z][a-z0-9 &'.-]{1,40})$",
    re.I,
)
_GOAL_HEAD = re.compile(
    r"(?P<goal>[a-z][a-z0-9 &'.-]{1,40}?)\s+(?:mein|me|towards|into)\s+.*?"
    r"\b(?:add|put|daal\w*|jama|contribute|save)\b",
    re.I,
)
_GOAL_TAIL = re.compile(
    r"\b(?:add|put|daal\w*|jama|contribute|save)\b.*?\b(?:to|into|towards)\s+"
    r"(?P<goal>[a-z][a-z0-9 &'.-]{1,40})$",
    re.I,
)
_GOAL_FOR = re.compile(
    r"\b(?:save|saving|keep)\b.*?\bfor\s+(?:a\s+)?(?P<goal>[a-z][a-z0-9 &'.-]{1,40}?)(?:\s+by\s+.*)?$", re.I
)
_GOAL_CREATE_DIRECT = re.compile(
    r"\b(?:create|new|set)\s+goal\s+(?:for\s+)?(?P<goal>[a-z][a-z0-9 &'.-]{1,40}?)(?:\s+by\s+.*)?$", re.I
)
_GOAL_FROM = re.compile(
    r"\b(?:withdraw|nikal\w*|remove|take out|wapis)\b.*?\b(?:from|se)\s+(?P<goal>[a-z][a-z0-9 &'.-]{1,40})$", re.I
)

_ACCOUNT_WORDS = ("cash", "bank", "upi", "wallet", "card", "hdfc", "sbi", "icici", "axis")


@dataclass
class Parsed:
    kind: str  # expense | income | transfer | goal_contribution
    amount_minor: int
    category: str | None = None
    account: str | None = None
    to_account: str | None = None
    payee: str | None = None
    note: str | None = None
    txn_date: date | None = None
    goal: str | None = None


def _amount_minor(text: str) -> int | None:
    match = _CURRENCY.search(text)
    if match:
        value = float(match.group(1).replace(",", ""))
    else:
        match = _K_SUFFIX.search(text)
        if match:
            value = float(match.group(1)) * 1000
        else:
            for candidate in _NUMBER.finditer(text):
                value = float(candidate.group(1).replace(",", ""))
                if 0 < value <= MAX_MINOR / 100:
                    break
            else:
                return None
    minor = rupees_to_paise(value)
    if minor <= 0 or minor > MAX_MINOR:
        return None
    return minor


def _date(text: str, today: date) -> date | None:
    for word, offset in _DATE_WORDS.items():
        if re.search(rf"\b{word}\b", text, re.I):
            return today + timedelta(days=offset)
    return None


def _goal_name(text: str) -> str | None:
    for pattern in (_GOAL_VERB_TAIL, _GOAL_HEAD, _GOAL_TAIL, _GOAL_FOR, _GOAL_CREATE_DIRECT, _GOAL_FROM):
        match = pattern.search(text)
        if match:
            name = match.group("goal").strip(" .")
            name = re.sub(r"\s+goal$", "", name, flags=re.I).strip()
            if name and not name.isdigit():
                return name
    return None


def _account(text: str) -> str | None:
    for word in _ACCOUNT_WORDS:
        if re.search(rf"\b{word}\b", text, re.I):
            return word
    return None


def _payee(text: str) -> str | None:
    match = re.search(r"\bat\s+([a-z0-9][a-z0-9 &'.-]{1,40})", text, re.I)
    if not match:
        match = re.search(r"\bfrom\s+([a-z0-9][a-z0-9 &'.-]{1,40})", text, re.I)
    if not match:
        return None
    payee = match.group(1).strip(" .")
    return payee if not payee.isdigit() else None


def parse_entry(text: str, today: date) -> Parsed | None:
    text = text.strip()
    if len(text) < 3:
        return None
    amount = _amount_minor(text)
    if amount is None:
        return None

    when = _date(text, today)
    account = _account(text)

    if _goal_name(text):
        goal = _goal_name(text)
        # Check if creating a new goal: "save 30000 for Goa trip"
        if re.search(r"\b(?:save|saving)\b.*?\bfor\b", text, re.I) or re.search(r"\b(?:create|new|set)\s+goal\b", text, re.I):
            return Parsed(
                kind="goal_create",
                amount_minor=amount,
                goal=goal,
                note=text,
                txn_date=when or today,
            )
        # Otherwise adding/withdrawing money from an existing goal
        if _GOAL_HINT.search(text) or _WITHDRAW.search(text):
            signed = -amount if _WITHDRAW.search(text) else amount
            return Parsed(
                kind="goal_contribution",
                amount_minor=signed,
                goal=goal,
                note=text,
                txn_date=when or today,
            )

    if _TRANSFER.search(text):
        match = re.search(r"\bfrom\s+([a-z]+)\s+to\s+([a-z]+)\b", text, re.I)
        if not match:
            match = re.search(r"\b([a-z]+)\s+se\s+([a-z]+)\s+(?:mein|me|ko)\b", text, re.I)
        if not match:
            match = re.search(r"\b([a-z]+)\s+to\s+([a-z]+)\b", text, re.I)
        if match:
            return Parsed(
                kind="transfer",
                amount_minor=amount,
                account=match.group(1).lower(),
                to_account=match.group(2).lower(),
                note=text,
                txn_date=when or today,
            )

    if _INCOME.search(text):
        category = "Salary" if re.search(r"\bsalary\b", text, re.I) else guess_category(text, "income")
        return Parsed(
            kind="income",
            amount_minor=amount,
            category=category or "Other Income",
            account=account,
            payee=_payee(text),
            note=text,
            txn_date=when or today,
        )

    category = guess_category(text, "expense")
    is_bare_number = text.replace(",", "").replace(".", "").replace("₹", "").replace("rs", "").replace("inr", "").strip().isdigit()
    if _EXPENSE.search(text) or category or _CURRENCY.search(text) or _K_SUFFIX.search(text) or is_bare_number:
        return Parsed(
            kind="expense",
            amount_minor=amount,
            category=category or "Other",
            account=account,
            payee=_payee(text),
            note=text,
            txn_date=when or today,
        )

    return None


_DASHBOARD_PATTERNS = re.compile(
    r"\b(dashboard|overview|how am i doing|how am i|kaisa chal raha|dikhao dashboard)\b",
    re.I,
)
_GOALS_PATTERNS = re.compile(
    r"\b(goals|my goals|savings goals|target|targets|goals dikhao)\b",
    re.I,
)
_SPENDING_PATTERNS = re.compile(
    r"\b(spending|where did my money go|category-wise|spent by category|kharcha kahan)\b",
    re.I,
)
_SAVINGS_PATTERNS = re.compile(
    r"\b(savings|saved|save|saving|kitna bacha|savings summary)\b",
    re.I,
)
_BUDGET_PATTERNS = re.compile(
    r"\b(budget|budgets|budget status|budget check|kitna budget)\b",
    re.I,
)
_BALANCES_PATTERNS = re.compile(
    r"\b(balance|balances|account balance|account balances|kitna paisa hai)\b",
    re.I,
)
_REWARDS_PATTERNS = re.compile(
    r"\b(reward|rewards|points|badges|streak|streak check)\b",
    re.I,
)


def _detect_period(text: str) -> str:
    lowered = text.lower()
    if "last week" in lowered or "pichle hafte" in lowered:
        return "last_week"
    if "week" in lowered or "hafte" in lowered:
        return "this_week"
    if "last month" in lowered or "pichle mahine" in lowered:
        return "last_month"
    if "year" in lowered or "saal" in lowered:
        return "this_year"
    return "this_month"


def parse_query(text: str) -> tuple[str, dict] | None:
    """Parse common read questions without needing any model."""
    text = text.strip()
    if not text:
        return None

    period = _detect_period(text)

    if re.search(r"\b(create\s+a?\s*goal|add\s+a?\s*goal|new\s+goal)\b", text, re.I):
        return "guide_goal", {}
    if re.search(r"\b(add\s+an?\s*expense|log\s+an?\s*expense|add\s+expense)\b", text, re.I):
        return "guide_expense", {}

    # Expense or income intent with missing amount
    if _EXPENSE.search(text) and not _amount_minor(text):
        category = guess_category(text, "expense")
        match = re.search(r"\b(?:on|for|pe|in)\s+([a-z0-9 &'.-]{2,30})", text, re.I)
        detail = match.group(1).strip() if match else None
        return "ask_amount", {"category": category, "detail": detail}

    if _INCOME.search(text) and not _amount_minor(text):
        return "ask_income_amount", {}

    if _DASHBOARD_PATTERNS.search(text):
        return "get_dashboard", {"period": period}
    if _GOALS_PATTERNS.search(text):
        return "get_goals", {}
    if _SPENDING_PATTERNS.search(text):
        return "get_spending_by_category", {"period": period}
    if _SAVINGS_PATTERNS.search(text):
        return "get_savings_summary", {"period": period}
    if _BUDGET_PATTERNS.search(text):
        return "get_budget_status", {}
    if _BALANCES_PATTERNS.search(text):
        return "get_account_balances", {}
    if _REWARDS_PATTERNS.search(text):
        return "get_rewards", {}

    return None
