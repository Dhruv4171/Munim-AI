from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from ..domain.categories import guess_category
from ..domain.money import rupees_to_paise

MAX_MINOR = 100_000_000_000  # ₹100 crore guard against parsing garbage

_CRORE = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:crores?|cr)\b", re.I)
_LAKH = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:lakhs?|lacs?)\b", re.I)
_THOUSAND = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:k|thousands?)\b", re.I)
_K_SUFFIX = _THOUSAND
_CURRENCY = re.compile(r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d{1,2})?)", re.I)
_NUMBER = re.compile(r"(?<![\d/:])(\d[\d,]*(?:\.\d{1,2})?)(?![\d/:])")

_DATE_WORDS = {"today": 0, "aaj": 0, "yesterday": -1, "kal": -1, "parso": -2}

# --- SAFETY & INTENT GUARDS (P0) ---
# Negation / cancellation: MUST NEVER trigger write actions!
_NEGATION = re.compile(
    r"\b(?:don'?t|do\s+not|dont|never|avoid|cancel|stop|remove|delete|"
    r"mat\s+(?:karo|karna|jodna|daal\w*|add|record|save|likho|rakhna)|"
    r"(?:add|record|save|jodna|daal\w*|likhna|rakhna)\s+mat|"
    r"\bmat\b|nahi\s+(?:kiya|hua|karna|kar|jodna|add|chahiye|hai|karenge)|na\s+karo)\b",
    re.I,
)

# Hypothetical / undecided: MUST NEVER trigger write actions!
_HYPOTHETICAL = re.compile(
    r"\b(?:might|may|thinking\s+of|planning\s+to|plan\s+to|plan\s+hai|consider(?:ing)?|"
    r"if\s+i|what\s+if|suppose|soch\s+raha|soch\s+rahi|kal\s+shayad|shayad|shyd|"
    r"karunga|karenge|karungi|future\s+me|aage\s+chal\s+ke)\b",
    re.I,
)

# Explicit questions: MUST NEVER trigger write actions!
_EXPLICIT_QUESTION = re.compile(
    r"\?|"
    r"\b(?:kya\s+(?:maine|humne|kisi|kharch|aaya|mila|diya|hua|gaya|kar\s+sakta))|"
    r"\b(?:tha\s+kya|the\s+kya|thi\s+kya|hai\s+kya|huye\s+kya|hue\s+kya|gaye\s+kya|aaye\s+kya|hua\s+tha\s+kya|diye\s+the\s+kya|bharwaya\s+tha\s+kya)|"
    r"\b(?:did\s+i|did\s+we|have\s+i|have\s+we|why\s+did|why\s+have|when\s+did|where\s+did|how\s+much\s+did|was\s+there)\b",
    re.I,
)

# Hedging words indicate uncertain/estimated entries that require user confirmation
_HEDGING = re.compile(
    r"\b(?:i\s+think|i\s+believe|probably|maybe|around|approx|approx\.|about|roughly|lagbhag|aas\s+paas|shayad)\b",
    re.I,
)

_INCOME = re.compile(
    r"\b(salary|income|received|receive|aaya|aya|mila|credited|refund|cashback|interest)\b",
    re.I,
)
_EXPENSE = re.compile(
    r"\b(spent|spend|paid|pay|bought|buy|cost|"
    r"kharch|kharcha|kharach|kharch\s+ho\s+gaye|uda\s+diye|udaye|udaya|uda\s+diya|"
    r"pi|piya|pee|piye|pi\s+li|khaya|khaye|kha\s+liya|"
    r"bharwaya|bharwayi|bharaya|dalwaya|dalwayi|"
    r"diya|diye|de\s+diye|de\s+diya|"
    r"gaya|gaye|chale\s+gaye|nikle|lag\s+gaye|lag\s+gaya|"
    r"kharida|kharidi|kharide|le\s+liya|liya|li)\b",
    re.I,
)
_TRANSFER = re.compile(r"\b(transfer|move|moved|bhej\w*|send)\b", re.I)
_WITHDRAW = re.compile(r"\b(withdraw|nikal\w*|remove|take out|wapis)\b", re.I)
_GOAL_HINT = re.compile(r"\b(goal|trip|fund|jama|daal\w*|contribute)\b", re.I)

_GOAL_VERB_TAIL = re.compile(
    r"\b(?:add|put|daal\w*|jama|contribute|save|deposit)\b.*?\b(?:mein|me|to|into|towards)\s+"
    r"(?P<goal>[a-z][a-z0-9 &'.-]{1,40})$",
    re.I,
)
_GOAL_HEAD = re.compile(
    r"(?P<goal>[a-z][a-z0-9 &'.-]{1,40}?)\s+(?:mein|me|towards|into)\s+.*?"
    r"\b(?:add|put|daal\w*|jama|contribute|save|deposit)\b",
    re.I,
)
_GOAL_TAIL = re.compile(
    r"\b(?:add|put|daal\w*|jama|contribute|save|deposit)\b.*?\b(?:to|into|towards)\s+"
    r"(?P<goal>[a-z][a-z0-9 &'.-]{1,40})$",
    re.I,
)
_GOAL_FOR = re.compile(
    r"\b(?:save|saving|keep|stash(?:\s+away)?)\b.*?\bfor\s+(?:a\s+)?(?P<goal>[a-z][a-z0-9 &'.-]{1,50}?)(?:\s+(?:costing|worth|target|around|about|approx|approx\.|of|amount|by|with|\d).*|$)",
    re.I,
)
_GOAL_CREATE_DIRECT = re.compile(
    r"\b(?:create|new|set|start)\s+(?:a\s+)?(?:new\s+)?goal\s+(?:for\s+)?(?:a\s+)?(?P<goal>[a-z][a-z0-9 &'.-]{1,50}?)(?:\s+(?:costing|worth|target|around|about|approx|approx\.|of|amount|by|with|\d).*|$)",
    re.I,
)
_GOAL_FROM = re.compile(
    r"\b(?:withdraw|nikal\w*|remove|take out|wapis)\b.*?\b(?:from|se)\s+(?P<goal>[a-z][a-z0-9 &'.-]{1,40})$", re.I
)

_ACCOUNT_WORDS = ("cash", "bank", "upi", "wallet", "card", "hdfc", "sbi", "icici", "axis")


@dataclass
class IntentCandidate:
    intent: str  # create_transaction | query_spending | set_budget | goal_action | negative_guard | hypothetical_guard | unknown
    confidence: float  # 0.0 to 1.0
    is_financial_write: bool
    requires_confirmation: bool = False
    entities: dict[str, Any] = field(default_factory=dict)
    reasoning: str = ""


@dataclass
class Parsed:
    kind: str  # expense | income | transfer | goal_contribution | goal_create | salary_budget_setup | negation_guard | hypothetical_guard
    amount_minor: int
    category: str | None = None
    account: str | None = None
    to_account: str | None = None
    payee: str | None = None
    note: str | None = None
    txn_date: date | None = None
    goal: str | None = None
    confidence: float = 1.0
    is_ambiguous: bool = False


def is_negative_intent(text: str) -> bool:
    """True if user wants to avoid, cancel, or explicitly NOT record an entry."""
    return bool(_NEGATION.search(text))


def is_hypothetical_intent(text: str) -> bool:
    """True if user is talking about future, hypothetical, or undecided spending."""
    return bool(_HYPOTHETICAL.search(text))


_QUESTION_STARTER = re.compile(
    r"^(?:what|why|should|can\s+(?:i|we|you)|could\s+(?:i|we|you)|do\s+(?:i|we|you)|does|did\s+(?:i|we|you)|is\s+(?:it|there)|are\s+there|when|where|who|how|am\s+i|kya\b)\s*",
    re.I,
)

_QUESTION_CLAUSE = re.compile(
    r"\?|"
    r"\b(?:did\s+i|did\s+we|have\s+i|have\s+we|why\s+did|why\s+have|when\s+did|where\s+did|how\s+much\s+did|was\s+there)\b|"
    r"\b(?:kya\s+(?:maine|humne|kisi|kharch|aaya|mila|diya|hua|gaya|kar\s+sakta))|"
    r"\b(?:tha\s+kya|the\s+kya|thi\s+kya|hai\s+kya|huye\s+kya|hue\s+kya|gaye\s+kya|aaye\s+kya|hua\s+tha\s+kya|diye\s+the\s+kya|bharwaya\s+tha\s+kya)\b|"
    r"\b(?:should\s+i|can\s+i\s+afford|worth\s+it|good\s+idea|advice|recommend|suggest)\b",
    re.I,
)


def is_question_intent(text: str) -> bool:
    """True if user is asking an interrogative question rather than stating an entry."""
    stripped = text.strip()
    if "?" in stripped:
        return True
    if _QUESTION_STARTER.search(stripped):
        return True
    if _QUESTION_CLAUSE.search(stripped):
        return True
    return False


def _amount_minor(text: str) -> int | None:
    match = _CRORE.search(text)
    if match:
        value = float(match.group(1)) * 10_000_000
    else:
        match = _LAKH.search(text)
        if match:
            value = float(match.group(1)) * 100_000
        else:
            match = _THOUSAND.search(text)
            if match:
                value = float(match.group(1)) * 1_000
            else:
                match = _CURRENCY.search(text)
                if match:
                    value = float(match.group(1).replace(",", ""))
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


def _clean_goal_name(name: str) -> str:
    name = name.strip(" .")
    name = re.sub(r"\s+goal$", "", name, flags=re.I).strip()
    # Strip amount phrases like "around 5 lakhs", "about 50k", "worth 10 lacs", "for 20000", "5 lakhs"
    name = re.sub(
        r"\b(?:around|about|approx|approx\.|of|worth|target|for)?\s*(?:rs\.?|inr|₹)?\s*\d+(?:\.\d+)?\s*(?:crores?|cr|lakhs?|lacs?|k|thousands?|rupees)?.*$",
        "",
        name,
        flags=re.I,
    ).strip(" .-")
    # Strip leading possessive like "my " or "our "
    name = re.sub(r"^(?:my|our)\s+", "", name, flags=re.I).strip(" .-")
    return name


def _goal_name(text: str) -> str | None:
    for pattern in (_GOAL_VERB_TAIL, _GOAL_HEAD, _GOAL_TAIL, _GOAL_FOR, _GOAL_CREATE_DIRECT, _GOAL_FROM):
        match = pattern.search(text)
        if match:
            name = _clean_goal_name(match.group("goal"))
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


def _parse_salary_budget(text: str) -> Parsed | None:
    # Do not treat salary credit ("salary aayi 50000") as budget setup
    if re.search(r"\b(credited|received|receive|aaya|aayi|aya|mila|got)\b", text, re.I):
        return None

    # Helper to extract salary amount
    def extract_sal(t: str) -> float | None:
        m2 = re.search(r"(\d[\d,]*)\s*(?:rs\.?|inr|₹)?\s*(?:ki\s+)?(?:monthly\s+)?(?:salary|income)\b", t, re.I)
        if m2:
            return float(m2.group(1).replace(",", ""))
        m = re.search(r"\b(?:my\s+)?(?:monthly\s+)?(?:salary|income)\b\s*(?:is|to|=|:)?\s*(?:rs\.?|inr|₹)?\s*(\d[\d,]*)", t, re.I)
        if m:
            return float(m.group(1).replace(",", ""))
        return None

    sal_val = extract_sal(text)

    # Helper to extract budget / spending limit
    def extract_bud(t: str, has_salary: bool = False) -> tuple[float | None, float | None]:
        # returns (budget_amount, percent)
        m_pct = re.search(r"\b(?:spend|spending|budget)\b.*?\b(\d{1,2})\s*%", t, re.I)
        if m_pct:
            return None, float(m_pct.group(1))
        if has_salary:
            words = r"spending\s+limit|spend\s+limit|spending\s+budget|budget\s+limit|budget|spending|spend|can\s+spend|spend\s+only|only\s+spend|max\s+spend"
        else:
            words = r"spending\s+limit|spend\s+limit|spending\s+budget|budget\s+limit|budget|can\s+spend|spend\s+only|only\s+spend|max\s+spend"
        m = re.search(rf"\b(?:{words})\b.*?(?:is|to|=|:|pe|par)?\s*(?:rs\.?|inr|₹)?\s*(\d[\d,]*)", t, re.I)
        if m:
            return float(m.group(1).replace(",", "")), None
        m2 = re.search(rf"(\d[\d,]*)\s*(?:rs\.?|inr|₹)?\s*(?:ka\s+)?(?:{words})\b", t, re.I)
        if m2:
            return float(m2.group(1).replace(",", "")), None
        return None, None

    bud_val, pct_val = extract_bud(text, has_salary=(sal_val is not None))

    # 1. Both salary and spending limit/percentage present
    if sal_val is not None and (bud_val is not None or pct_val is not None):
        if pct_val is not None:
            return Parsed(kind="salary_budget_setup", amount_minor=rupees_to_paise(sal_val), note=f"pct:{pct_val}")
        if bud_val is not None and sal_val != bud_val:
            return Parsed(kind="salary_budget_setup", amount_minor=rupees_to_paise(sal_val), payee=str(bud_val))

    # 2. Spending limit alone (e.g. "set spending limit to 20000", "budget 20000 kar do")
    if bud_val is not None and sal_val is None:
        return Parsed(kind="salary_budget_setup", amount_minor=0, payee=str(bud_val))

    if pct_val is not None and sal_val is None:
        return Parsed(kind="salary_budget_setup", amount_minor=0, note=f"pct:{pct_val}")

    # 3. Monthly salary alone (e.g. "my monthly salary is 50000", "salary 50000 kar do")
    if sal_val is not None and bud_val is None:
        return Parsed(kind="salary_budget_setup", amount_minor=rupees_to_paise(sal_val))

    # Fallback to existing regex matchers for edge cases
    m_hinglish_budget = re.search(
        r"\b(?:spending\s+limit|spending\s+budget|spending|budget|limit)\b.*?\b(?:rs\.?|inr|₹)?\s*(\d[\d,]*)\b.*?\b(?:pe|par|to|at)?\s*(?:set|rakh|rakho|kar|kardo)\b|"
        r"\b(?:set|rakh|rakho|kar\s*do|kardo)\b.*?\b(?:spending\s+limit|spending\s+budget|spending|budget|limit)\b.*?\b(?:to|pe|par|at|as)?\s*(?:rs\.?|inr|₹)?\s*(\d[\d,]*)\b|"
        r"\b(?:isko|ise|it|usko|use)\b.*?\b(?:rs\.?|inr|₹)?\s*(\d[\d,]*)\b.*?\b(?:pe|par)\s*(?:set|rakh|rakho)\b",
        text,
        re.I,
    )
    if m_hinglish_budget:
        val = next(g for g in m_hinglish_budget.groups() if g is not None)
        budget = float(val.replace(",", ""))
        return Parsed(kind="salary_budget_setup", amount_minor=0, payee=str(budget))

    return None


_INTERROGATIVE = re.compile(
    r"\b(?:what|why|should|shouldn't|can|could|is|are|do|does|did|has|have|"
    r"would|will|when|where|who|which|whom|whose|how|am|kaun|kyun|kya|kaise|"
    r"kitna|kitni|kitne|kahan|kab|hogi|chahiye|sakta|sakti|batao|bataiye|dikhao)\b",
    re.I,
)


def looks_like_question(text: str) -> bool:
    """True for something the user is asking, not an entry they are logging."""
    stripped = text.strip()
    if "?" in stripped:
        return True
    if _INTERROGATIVE.search(stripped):
        return True
    return bool(
        re.search(
            r"\b(?:good idea|worth it|should i|can i|do i|will i|best|advise|"
            r"recommend|suggest|opinion|suggests|better to)\b",
            stripped,
            re.I,
        )
    )


def parse_entry(text: str, today: date) -> Parsed | None:
    text = text.strip()
    if len(text) < 3:
        return None

    # SAFETY CHECK 1: Negation statements ("Don't record 200 for chai", "500 mat jodna")
    if is_negative_intent(text):
        return Parsed(
            kind="negation_guard",
            amount_minor=0,
            note="do_not_record",
            confidence=1.0,
        )

    # SAFETY CHECK 2: Hypothetical statements ("I might spend 500 tomorrow", "Soch raha hoon")
    if is_hypothetical_intent(text):
        return Parsed(
            kind="hypothetical_guard",
            amount_minor=0,
            note="hypothetical",
            confidence=1.0,
        )

    # SAFETY CHECK 3: Questions ("Kal 500 petrol bharwaya tha kya?", "Why did I spend 500?")
    # Questions MUST NEVER be parsed as transaction creation entries!
    if is_question_intent(text):
        return None

    amount = _amount_minor(text)
    if amount is None:
        return None

    # Check for hedging / estimation: ("I think I spent around 200 on chai")
    is_hedged = bool(_HEDGING.search(text))
    confidence = 0.70 if is_hedged else 0.98

    when = _date(text, today)
    account = _account(text)

    if _goal_name(text):
        goal = _goal_name(text)
        # Check if creating a new goal: "save 30000 for Goa trip"
        if re.search(r"\b(?:save|saving|stash|stash\s+away)\b.*?\bfor\b", text, re.I) or re.search(r"\b(?:create|new|set|start)\s+(?:a\s+)?(?:new\s+)?goal\b", text, re.I):
            return Parsed(
                kind="goal_create",
                amount_minor=amount,
                goal=goal,
                note=text,
                txn_date=when or today,
                confidence=confidence,
                is_ambiguous=is_hedged,
            )
        # Otherwise adding/withdrawing money from an existing goal
        signed = -amount if _WITHDRAW.search(text) else amount
        return Parsed(
            kind="goal_contribution",
            amount_minor=signed,
            goal=goal,
            note=text,
            txn_date=when or today,
            confidence=confidence,
            is_ambiguous=is_hedged,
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
                confidence=confidence,
                is_ambiguous=is_hedged,
            )

    # Salary and spending budget configuration
    m_budget = _parse_salary_budget(text)
    if m_budget:
        return m_budget

    if _INCOME.search(text):
        # Do not treat spending statements like "spent 500 from salary" or "can spend 15000 of salary" as income!
        if _EXPENSE.search(text) or re.search(r"\b(spend|spending|kharch|kharcha)\b", text, re.I):
            pass
        elif not re.search(r"\b(credited|received|receive|aaya|aya|mila|got|refund|cashback|interest)\b", text, re.I) and re.search(r"\bsalary\b", text, re.I):
            # Bare salary setup
            sal = _amount_minor(text)
            if sal:
                return Parsed(kind="salary_budget_setup", amount_minor=sal)
        else:
            category = "Salary" if re.search(r"\bsalary\b", text, re.I) else guess_category(text, "income")
            return Parsed(
                kind="income",
                amount_minor=amount,
                category=category or "Other Income",
                account=account,
                payee=_payee(text),
                note=text,
                txn_date=when or today,
                confidence=confidence,
                is_ambiguous=is_hedged,
            )

    category = guess_category(text, "expense")
    is_bare_number = text.replace(",", "").replace(".", "").replace("₹", "").replace("rs", "").replace("inr", "").strip().isdigit()
    if _EXPENSE.search(text) or category or _CURRENCY.search(text) or _THOUSAND.search(text) or _LAKH.search(text) or _CRORE.search(text) or is_bare_number:
        return Parsed(
            kind="expense",
            amount_minor=amount,
            category=category or "Other",
            account=account,
            payee=_payee(text),
            note=text,
            txn_date=when or today,
            confidence=confidence,
            is_ambiguous=is_hedged,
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
    r"\b(spending\s+(?:breakdown|summary|by\s+category)|where did my money go|where did (?:i|we|my money) spend|"
    r"how much did (?:i|we) spend|spend(?:ing)? the most|biggest|largest|"
    r"top categor|category-wise|spent by category|kharcha kahan|sabse jyada kharcha)\b",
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

    # Read questions come first: "where did I spend the most?" is a question,
    # not an incomplete expense. Only a bare entry with no amount asks back.
    # Questions asking for advice go to the model; only questions about the
    # user's own numbers are answered from data.
    if looks_like_question(text) and re.search(
        r"\b(best|good idea|worth it|should i|advice|advise|recommend|"
        r"suggest|plan for|opinion|better to|limit|budget|salary|income|bacha|baki|kitna\s+aur)\b",
        text,
        re.I,
    ):
        return None

    # Past transaction query questions: e.g. "Kal 500 petrol bharwaya tha kya?", "Why did I spend 500?", "Did I spend 500 on chai?"
    if is_question_intent(text) and (_amount_minor(text) or guess_category(text, "expense") or re.search(r"\b(?:petrol|chai|coffee|groceries|sabzi|dinner|lunch)\b", text, re.I)):
        amt = _amount_minor(text)
        cat = guess_category(text, "expense")
        amt_val = (amt / 100) if amt else None
        args: dict[str, Any] = {"period": period}
        if cat:
            args["category"] = cat
        if amt_val:
            args["min_amount"] = amt_val
            args["max_amount"] = amt_val
        m_word = re.search(r"\b(petrol|chai|coffee|groceries|sabzi|dinner|lunch|breakfast|recharge|metro|uber|ola)\b", text, re.I)
        if m_word:
            args["query"] = m_word.group(1).lower()
        return "list_transactions", args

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

    # A half-written entry with no amount asks back. A question never does:
    # "should I buy a new phone?" is not a missing-amount expense.
    if looks_like_question(text):
        return None

    if _EXPENSE.search(text) and not _amount_minor(text):
        category = guess_category(text, "expense")
        match = re.search(r"\b(?:on|for|pe|in)\s+([a-z0-9 &'.-]{2,30})", text, re.I)
        detail = match.group(1).strip() if match else None
        return "ask_amount", {"category": category, "detail": detail}

    if _INCOME.search(text) and not _amount_minor(text):
        return "ask_income_amount", {}

    return None
