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
    r"\b(?:save|saving|keep)\b.*?\bfor\s+(?P<goal>[a-z][a-z0-9 &'.-]{1,40})$", re.I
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
    for pattern in (_GOAL_VERB_TAIL, _GOAL_HEAD, _GOAL_TAIL, _GOAL_FOR, _GOAL_FROM):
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

    if _GOAL_HINT.search(text) and _goal_name(text):
        goal = _goal_name(text)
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
    if _EXPENSE.search(text) or category:
        return Parsed(
            kind="expense",
            amount_minor=amount,
            category=category,
            account=account,
            payee=_payee(text),
            note=text,
            txn_date=when or today,
        )

    return None
