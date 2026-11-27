from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from . import cards
from .context import Snapshot
from .llm import get_llm
from .parser import (
    Parsed,
    is_hypothetical_intent,
    is_negative_intent,
    is_question_intent,
    parse_entry,
    parse_query,
)
from .prompts import system_prompt
from .tools import (
    WRITE_TOOLS,
    Ctx,
    ToolError,
    ToolResult,
    propose,
    run_read,
    validate_args,
)

logger = logging.getLogger("munim.agent")


_GREETING = re.compile(
    r"^(?:"
    r"(?:hi+|hey+|hello+|hll+|hlo+|namaste+|namaskar+|pranam+|hola+|good\s+(?:morning|afternoon|evening|day)|sup|yo)"
    r"(?:\s+(?:munim(?:\s*jii?|ji)?|dost|bhai|yaar))?"
    r"(?:\s*(?:kaise\s+ho(?:\s+aap)?|kaisa\s+ho(?:\s+aap)?|kaise\s+hain(?:\s+aap)?|kese\s+ho|how\s+are\s+you|sab\s+theek|kya\s+haal\s+hai|kya\s+hal\s+hai))?"
    r"|"
    r"(?:munim(?:\s*jii?|ji)?)\s*(?:kaise\s+ho(?:\s+aap)?|kaisa\s+ho(?:\s+aap)?|kaise\s+hain(?:\s+aap)?|namaste+|pranam+)?"
    r"|"
    r"(?:kaise\s+ho(?:\s+aap)?|kaisa\s+ho(?:\s+aap)?|kaise\s+hain(?:\s+aap)?|kese\s+ho|how\s+are\s+you|kya\s+haal\s+hai|sab\s+theek)"
    r"(?:\s+(?:munim(?:\s*jii?|ji)?|dost|bhai|aap))?"
    r")[\s.?!]*$",
    re.I,
)
_HELP_OR_CAPABILITIES = re.compile(
    r"\b(?:how\s+can\s+you\s+help|what\s+can\s+you\s+do|what\s+do\s+you\s+do|help(?:\s+me)?|who\s+are\s+you|kya\s+kar\s+sakte\s+ho|kaise\s+madad|capabilities|features)\b",
    re.I,
)
_ADVICE_QUESTION = re.compile(
    r"\b(?:good idea|worth it|should i|can i afford|can i spend|can i buy|can i purchase|should i buy|should i spend|advice|advise|recommend|"
    r"suggest(?:ion)?|is it better|should we|shall i|opinion|do you think)\b",
    re.I,
)
_HAS_NUMBER = re.compile(r"\d|[₹]|\b(?:rs|inr|rupees|k|lakhs?|lacs?|crores?|cr)\b", re.I)


@dataclass
class Plan:
    tool: str | None = None
    arguments: dict = field(default_factory=dict)
    reply: str | None = None
    source: str = "none"  # rule | llm | none
    chips: list[str] = field(default_factory=list)


def plan_from_parsed(parsed: Parsed) -> Plan:
    if parsed.kind == "negation_guard":
        return Plan(
            reply="Theek hai, maine ise record nahi kiya. Koi aur transaction ya budget check karna ho toh batayein!",
            source="rule",
        )
    if parsed.kind == "hypothetical_guard":
        return Plan(
            reply="Samajh gaya! Jab aap yeh kharcha sach me kar lein, tab batayein — main tabhi record karunga.",
            source="rule",
        )

    amount = parsed.amount_minor / 100
    when = parsed.txn_date.isoformat() if parsed.txn_date else None

    # Ambiguous / hedged action: ask for confirmation instead of immediately writing
    if parsed.is_ambiguous or parsed.confidence < 0.95:
        cat = f" on {parsed.category.lower()}" if parsed.category else ""
        reply = f"Aapne lagbhag ₹{amount:,.0f}{cat} mention kiya. Kya main ise record kar doon?"
        chips = [f"spent {int(amount)}{cat}", "Nahi, mat karo"]
        return Plan(reply=reply, source="rule", chips=chips)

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
    if parsed.kind == "salary_budget_setup":
        salary = parsed.amount_minor / 100 if parsed.amount_minor > 0 else None
        budget = float(parsed.payee) if parsed.payee else None
        pct = float(parsed.note.split(":")[1]) if parsed.note and parsed.note.startswith("pct:") else None
        args = {}
        if salary is not None:
            args["salary"] = salary
        if budget is not None:
            args["spending_budget"] = budget
        if pct is not None:
            args["spending_percent"] = pct
        return Plan("set_salary_budget", args, source="rule")
    return Plan()


def _check_salary_or_budget_query(clean: str, snapshot: Snapshot) -> Plan | None:
    # If the user is configuring/setting salary or budget with an amount, let parser handle it
    if _HAS_NUMBER.search(clean) and re.search(r"\b(?:set|rakh|rakho|kar\s*do|kardo|make|pe\s+set)\b", clean, re.I):
        return None

    sal_minor = getattr(snapshot.profile, "monthly_income_minor", None)
    budget_minor = getattr(snapshot.profile, "spending_budget_minor", None)
    spent_minor = getattr(snapshot, "month_spent_minor", 0)
    spent_val = spent_minor / 100

    # 1. How much can I spend / How much budget is left / kitna kharcha kar sakta hoon
    if re.search(
        r"\b(?:kitna|kitne|how\s+much)\b.*?\b(?:karcha|kharcha|kharch|spend|spending)\b.*?\b(?:kar\s+sakta|kar\s+sakti|kar\s+sakte|karu|karun|bache|bacha|baki|left|allowed|hoga)\b|"
        r"\b(?:main\s+kitna|how\s+much\s+can\s+i)\b.*?\b(?:karcha|kharcha|kharch|spend)\b|"
        r"\b(?:kitna\s+(?:budget|paisa|amount)?\s*(?:aur\s+)?(?:bacha|baki))\b|"
        r"\b(?:budget\s+(?:kitna\s+)?(?:aur\s+)?(?:bacha|baki))\b|"
        r"\b(?:aur\s+kitna\s+(?:karcha|kharcha|kharch|spend))\b",
        clean,
        re.I,
    ):
        if budget_minor is not None:
            budget_val = budget_minor / 100
            left_val = budget_val - spent_val
            if left_val >= 0:
                reply = (
                    f"Aapka monthly spending budget **₹{budget_val:,.0f}** hai.\n"
                    f"Is mahine abhi tak **₹{spent_val:,.0f}** kharch ho chuka hai, toh aapke paas abhi **₹{left_val:,.0f}** ka spending budget bacha hai."
                )
            else:
                over_val = spent_val - budget_val
                reply = (
                    f"Aapka monthly spending budget **₹{budget_val:,.0f}** tha.\n"
                    f"Is mahine aap **₹{spent_val:,.0f}** kharch kar chuke hain, jo aapki limit se **₹{over_val:,.0f}** zyada hai!"
                )
            return Plan(reply=reply, source="rule")
        elif sal_minor is not None:
            sal_val = sal_minor / 100
            left_val = sal_val - spent_val
            if left_val >= 0:
                reply = (
                    f"Aapki monthly salary **₹{sal_val:,.0f}** hai.\n"
                    f"Is mahine abhi tak **₹{spent_val:,.0f}** kharcha hua hai, toh salary me se abhi **₹{left_val:,.0f}** bache hain.\n"
                    f"(Agar monthly spending budget limit set karni ho toh bol sakte hain: *“spend 30000 of salary”*)."
                )
            else:
                reply = (
                    f"Aapki monthly salary ₹{sal_val:,.0f} hai, aur is mahine ₹{spent_val:,.0f} kharcha ho chuka hai (salary se zyada)!"
                )
            return Plan(reply=reply, source="rule")
        else:
            reply = (
                f"Is mahine abhi tak aapne **₹{spent_val:,.0f}** kharch kiye hain.\n"
                f"Aapne abhi spending budget ya salary limit set nahi ki hai, isliye bacha hua budget calculate nahi ho sakta. Set karne ke liye bol sakte hain: *“salary 50000, spend 30000”*."
            )
            return Plan(reply=reply, source="rule")

    # 2. Salary / Income status query: e.g. "Meri salary kitni hai", "salary aayi nahi but hai kitni", "salary kitni hai batana"
    if re.search(
        r"\b(?:salary|income)\b.*?\b(?:kitni|kitna|kya|what|how\s+much|check|batao|bataiye|batana|hai\s+kitni|kitni\s+hai)\b|"
        r"\b(?:kitni|kitna|kya|what|how\s+much)\b.*?\b(?:salary|income)\b",
        clean,
        re.I,
    ):
        if sal_minor is not None:
            sal_val = sal_minor / 100
            reply = f"Aapki monthly salary **₹{sal_val:,.0f}** set hai."
            if budget_minor is not None:
                budget_val = budget_minor / 100
                left_val = budget_val - spent_val
                if left_val >= 0:
                    reply += f"\nMonthly spending limit **₹{budget_val:,.0f}** hai (abhi tak ₹{spent_val:,.0f} kharch hua, **₹{left_val:,.0f}** bacha hai)."
                else:
                    reply += f"\nMonthly spending limit **₹{budget_val:,.0f}** hai (is mahine ₹{spent_val:,.0f} kharch hua, limit cross ho gayi hai)."
            else:
                left_val = sal_val - spent_val
                if left_val >= 0:
                    reply += f"\nIs mahine abhi tak ₹{spent_val:,.0f} kharch hua hai, toh salary me se abhi **₹{left_val:,.0f}** bache hain."
            reply += "\nAgar change karna chahein toh bol sakte hain: *“set salary 60000”*."
            return Plan(reply=reply, source="rule")
        else:
            reply = (
                "Abhi aapne monthly salary set nahi ki hai.\n"
                "Aap apni salary aur spending limit set karne ke liye bol sakte hain:\n"
                "• *“salary 50000, spend 30000”* ya *“my salary is 50000”*"
            )
            return Plan(reply=reply, source="rule")

    # 3. Spending budget / limit query: e.g. "Koi spending limit hai", "Mera budget kitna hai", "spending limit kya hai"
    if re.search(
        r"\b(?:koi\s+(?:spending\s+)?limit|spending\s+limit\s+hai|spending\s+budget\s+hai|limit\s+hai)\b|"
        r"\b(?:budget|limit)\b.*?\b(?:kitna|kitni|kya|what|how\s+much|check|batao|bataiye|batana|hai|hoga|hogi)\b|"
        r"\b(?:kitna|kitni|kya|what|how\s+much|koi|check)\b.*?\b(?:spending\s+limit|spending\s+budget|budget|limit)\b",
        clean,
        re.I,
    ):
        if budget_minor is not None:
            budget_val = budget_minor / 100
            left_val = budget_val - spent_val
            if left_val >= 0:
                reply = (
                    f"Haan, aapka monthly spending limit **₹{budget_val:,.0f}** set hai.\n"
                    f"Is mahine abhi tak **₹{spent_val:,.0f}** kharch hua hai, toh aapke paas abhi **₹{left_val:,.0f}** bacha hai."
                )
            else:
                over_val = spent_val - budget_val
                reply = (
                    f"Haan, aapka monthly spending limit **₹{budget_val:,.0f}** set hai.\n"
                    f"Is mahine aap ₹{spent_val:,.0f} kharch kar chuke hain (limit se ₹{over_val:,.0f} zyada)."
                )
            return Plan(reply=reply, source="rule")
        else:
            reply = (
                "Abhi aapne koi monthly spending limit set nahi kiya hai.\n"
                "Aap limit set karne ke liye bol sakte hain: *“spending limit 20000 kar do”* ya *“salary 50000, spend 30000”*."
            )
            return Plan(reply=reply, source="rule")

    return None


async def resolve_contextual_command(
    clean: str, snapshot: Snapshot, conn: Any, user_id: uuid.UUID
) -> Plan | None:
    """Resolves contextual follow-up commands (e.g. 'Actually make it 700', 'Cancel it', '100 kam kar do')."""
    from ..domain import pending as pending_domain
    from ..domain import transactions as txn_domain

    # 1. Cancellation of active pending draft: e.g. "cancel it", "rehne do", "mat karo", "isko cancel kar do", "cancel karo"
    if re.search(
        r"\b(?:cancel(?:\s+it|\s+this|\s+that|\s+draft|\s+kar\s*do|\s+kardo|\s+karo)?|"
        r"rehne\s+do|mat\s+karo|discard|drop\s+it|nahi\s+karna|hata\s+do|"
        r"isko\s+(?:bhi\s+)?cancel|cancel\s+kar\s*dena)\b",
        clean,
        re.I,
    ):
        pending_action = await pending_domain.get_latest_pending(conn, user_id)
        if pending_action:
            await pending_domain.reject(conn, user_id, pending_action["id"])
            return Plan(
                reply="Theek hai, pichla draft cancel kar diya gaya hai. Kuch bhi save nahi hua.",
                source="rule",
            )

    # 2. Relative Delta adjustment: e.g. "pichle wale expense ko 100 kam kar", "100 kam kar do", "100 badha do"
    m_delta_minus = re.search(
        r"\b(?:rs\.?|inr|₹)?\s*(\d[\d,]*)\s*(?:kam|ghata|less|minus)\b|"
        r"\b(?:kam|ghata|less|minus)\s*(?:kar\s*do|kardo|karo)?\s*(?:rs\.?|inr|₹)?\s*(\d[\d,]*)",
        clean,
        re.I,
    )
    m_delta_plus = re.search(
        r"\b(?:rs\.?|inr|₹)?\s*(\d[\d,]*)\s*(?:badha|zyada|more|plus)\b|"
        r"\b(?:badha|zyada|more|plus)\s*(?:kar\s*do|kardo|karo)?\s*(?:rs\.?|inr|₹)?\s*(\d[\d,]*)",
        clean,
        re.I,
    )

    if m_delta_minus or m_delta_plus:
        is_minus = bool(m_delta_minus)
        match = m_delta_minus if is_minus else m_delta_plus
        delta = float(next(g for g in match.groups() if g is not None).replace(",", ""))

        # Check pending first
        pending_action = await pending_domain.get_latest_pending(conn, user_id)
        if pending_action and pending_action["action"] == "create_transaction":
            old_args = pending_action["args"]
            old_amt = old_args.get("amount_minor", 0) / 100
            new_amt = max(0.0, old_amt - delta if is_minus else old_amt + delta)
            await pending_domain.reject(conn, user_id, pending_action["id"])
            cat = old_args.get("category", "Expense")
            return Plan(
                "propose_transaction",
                {
                    "type": old_args.get("type", "expense"),
                    "amount": new_amt,
                    "category": cat,
                    "account": old_args.get("account"),
                    "payee": old_args.get("payee"),
                    "note": old_args.get("note"),
                    "date": old_args.get("txn_date"),
                },
                reply=f"Pichle draft ({cat}) ko update karke ₹{new_amt:,.0f} kar diya hai. Save karne ke liye Confirm karein.",
                source="rule",
            )

        # Otherwise check committed transaction
        last_txn = await txn_domain.get_latest_transaction(conn, user_id)
        if last_txn:
            old_amt = last_txn["amount_minor"] / 100
            new_amt = max(0.0, old_amt - delta if is_minus else old_amt + delta)
            cat = last_txn.get("category") or "Expense"
            return Plan(
                "propose_transaction_edit",
                {
                    "transaction_id": last_txn["id"],
                    "amount": new_amt,
                },
                reply=f"Pichle transaction ({cat}) ka amount ₹{old_amt:,.0f} se badal kar ₹{new_amt:,.0f} karne ka draft ready hai. Confirm karein.",
                source="rule",
            )

    # 3. Absolute amount modification: e.g. "Actually, make it 700", "make it 700", "700 kar do", "change to 700"
    m_edit = re.search(
        r"^(?:actually|wait|arre|arrey|nahi|bhai|no|sirf|pichla|last)?[\s,]*"
        r"(?:make\s+it|change\s+(?:it\s+)?to|update\s+(?:it\s+)?to|set\s+(?:it\s+)?to)?[\s,]*"
        r"(?:isko|ise|it|amount|yeh)?[\s,]*"
        r"(?:rs\.?|inr|₹)?\s*(\d[\d,]*)\s*"
        r"(?:kar\s*do|kardo|karo|bana\s*do|tha|thi|hoga|rakh\s*do|pe\s+kar\s*do)?[\s.?!]*$",
        clean,
        re.I,
    )
    if m_edit and not re.search(r"\b(salary|income|saving|goal|budget|chai|petrol|groceries|sabzi)\b", clean, re.I):
        val_str = m_edit.group(1)
        if val_str:
            new_amount = float(val_str.replace(",", ""))

            # A) Check active pending action
            pending_action = await pending_domain.get_latest_pending(conn, user_id)
            if pending_action and pending_action["action"] == "create_transaction":
                old_args = pending_action["args"]
                await pending_domain.reject(conn, user_id, pending_action["id"])
                cat = old_args.get("category", "Expense")
                return Plan(
                    "propose_transaction",
                    {
                        "type": old_args.get("type", "expense"),
                        "amount": new_amount,
                        "category": cat,
                        "account": old_args.get("account"),
                        "payee": old_args.get("payee"),
                        "note": old_args.get("note"),
                        "date": old_args.get("txn_date"),
                    },
                    reply=f"Pichle draft ({cat}) ko update karke ₹{new_amount:,.0f} kar diya hai. Save karne ke liye Confirm karein.",
                    source="rule",
                )

            # B) Check committed transaction
            last_txn = await txn_domain.get_latest_transaction(conn, user_id)
            if last_txn:
                cat = last_txn.get("category") or "Expense"
                return Plan(
                    "propose_transaction_edit",
                    {
                        "transaction_id": last_txn["id"],
                        "amount": new_amount,
                    },
                    reply=f"Pichle transaction ({cat}) ka amount ₹{new_amount:,.0f} karne ka draft ready hai. Confirm karein.",
                    source="rule",
                )

    return None


async def decide(
    text: str,
    snapshot: Snapshot,
    *,
    allow_llm: bool = True,
    conn: Any = None,
    user_id: uuid.UUID | None = None,
) -> Plan:
    """Rule parser first; the model only sees what the rules could not parse."""
    clean = text.strip()

    # P1 CONTEXTUAL RESOLUTION: Resolve follow-up commands against active draft or recent transaction
    if conn is not None and user_id is not None:
        ctx_plan = await resolve_contextual_command(clean, snapshot, conn, user_id)
        if ctx_plan is not None:
            return ctx_plan

    # Direct language selection or change request:
    m_lang = re.search(
        r"^(?:hinglish|english|hindi|हिंदी)$|"
        r"\b(?:talk|speak|chat)\s+in\s+(english|hinglish|hindi)\b|"
        r"\b(english|hinglish|hindi)\s*(?:me|mein)?\s*(?:baat\s+karo|bolo|me\s+bolo)\b|"
        r"\b(?:switch\s+to|change\s+to|set\s+language\s+to)\s+(english|hinglish|hindi)\b",
        clean,
        re.I,
    )
    if m_lang:
        val = clean.lower() if not m_lang.groups() or not any(m_lang.groups()) else next(g for g in m_lang.groups() if g is not None).lower()
        if "hinglish" in val:
            target_lang = "hinglish"
        elif "eng" in val:
            target_lang = "english"
        elif "hin" in val or "हिंदी" in val:
            target_lang = "hindi"
        else:
            target_lang = "hinglish"
        return Plan("set_language", {"language": target_lang}, source="rule")

    if re.search(r"\b(?:change\s+language|language\s+change|bhasha\s+badlo|language\s+badlo|switch\s+language|choose\s+language|select\s+language)\b", clean, re.I):
        return Plan(tool="guide_language", source="rule")

    if _GREETING.match(clean):
        if re.search(r"\b(?:kaise|kaisa|kese|how\s+are|kya\s+haal|kya\s+hal)\b", clean, re.I):
            reply = "Namaste! Main bilkul badhiya hoon, aap bataiye aap kaise hain? Aaj kharcha ya budget me kya check ya record karna chahenge?"
        else:
            reply = "Namaste! Main aapka personal finance dost Munim jii hoon. Aaj aap kya check ya record karna chahenge?"
        return Plan(reply=reply, source="rule")
    if re.search(r"\b(?:chai|tea|coffee)\b.*?\b(?:peoge|piyoge|pioge|peeyoge|peeni|loge|piyo|lelo|pilao)\b|\b(?:peoge|piyoge|pioge|peeyoge|peeni|loge|piyo|pilao)\b.*?\b(?:chai|tea|coffee)\b", clean, re.I):
        reply = "Arrey shukriya! Main AI hoon toh chai nahi pee sakta, par aap zaroor enjoy kijiye! Agar chai pe koi kharcha hua ho toh bata dijiyega, main note kar lunga (jaise: *“spent 20 on chai”*)."
        chips = ["spent 20 on chai", "Show dashboard", "Add expense"]
        return Plan(reply=reply, source="rule")
    if _HELP_OR_CAPABILITIES.search(clean) and not _HAS_NUMBER.search(clean):
        return Plan(
            reply=(
                "Main hoon **Munim jii**, aapka personal finance dost! Main aapke liye yeh sab kar sakta hoon:\n\n"
                "• **Kharche & Income Log Karna:** jaise *“spent 450 on groceries”* ya *“salary aaya 50000”*\n"
                "• **Savings Goals Track Karna:** jaise *“save 30000 for Goa trip”* ya *“add 2000 to Goa trip”*\n"
                "• **Budget Set Karna:** jaise *“salary 50000 spend 30000”*\n"
                "• **Financial Status Check Karna:** jaise *“show dashboard”*, *“kahan kharch hua”*, ya *“check balance”*"
            ),
            source="rule",
        )
    if _ADVICE_QUESTION.search(clean):
        budget_minor = getattr(snapshot.profile, "spending_budget_minor", None)
        amt_match = re.search(r"\b(\d[\d,]*)\b", clean)
        cost = float(amt_match.group(1).replace(",", "")) if amt_match else None
        reply = "Main financial purchase advice toh nahi de sakta, par aapke budget facts yeh hain:\n"
        if budget_minor is not None:
            budget_val = budget_minor / 100
            reply += f"• Aapka monthly spending limit **₹{budget_val:,.0f}** hai.\n"
            if cost is not None:
                if cost > budget_val:
                    over = cost - budget_val
                    reply += f"• ₹{cost:,.0f} ka kharcha aapke monthly limit se **₹{over:,.0f}** zyada hai.\n"
                else:
                    left = budget_val - cost
                    reply += f"• ₹{cost:,.0f} ka kharcha aapke budget ke andar hai (₹{left:,.0f} bachega).\n"
        elif cost is not None:
            reply += f"• Abhi aapne koi monthly spending limit set nahi kiya hai.\n"
        item_match = re.search(
            r"\b(?:buy|purchase|get|order)\s+(?:(?:a|an|the)\s+)?([a-zA-Z0-9\s]{2,25}?)(?:\s+(?:for|at|costing|worth)\b|\?|$)",
            clean,
            re.I,
        )
        if not item_match:
            item_match = re.search(r"\b(?:on|for)\s+([a-zA-Z\s]{2,20})", clean, re.I)
        item = item_match.group(1).strip(" ?.") if item_match else "yeh"
        example_amt = f"{int(cost)}" if cost is not None else "amount"
        reply += f"\nAgar aap ise kharidte hain, toh bas bol dijiyega *“spent {example_amt} on {item}”* aur main record kar dunga!"
        return Plan(reply=reply, source="rule")

    status_plan = _check_salary_or_budget_query(clean, snapshot)
    if status_plan is not None:
        return status_plan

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

    plan = Plan(decision.tool, decision.arguments, decision.reply, source="llm")
    return _ground(plan, text, snapshot)


#: Tools that write a number the user must have stated themselves.
_AMOUNT_TOOLS = {
    "propose_transaction",
    "propose_budget",
    "propose_goal",
    "propose_goal_contribution",
}


def _ground(plan: Plan, text: str, snapshot: Snapshot | None = None) -> Plan:
    """Drop a write the user never asked for or protect against model hallucinations."""
    clean = text.strip()

    if plan.tool not in _AMOUNT_TOOLS:
        return plan

    # An advice question is not a half-written entry
    if _ADVICE_QUESTION.search(clean):
        logger.info("dropping ungrounded %s for advice question %r", plan.tool, clean)
        return Plan(reply=_CANT_ADVISE, source="llm")

    # CRITICAL P0 SAFETY GUARDS:
    # If the user message is negative, hypothetical, or an interrogative question,
    # NEVER allow a write tool to execute even if the LLM hallucinated one!
    if is_negative_intent(clean):
        logger.info("dropping write %s for negative statement %r", plan.tool, clean)
        return Plan(
            reply="Theek hai, maine ise record nahi kiya. Koi aur transaction ya budget check karna ho toh batayein!",
            source="llm",
        )
    if is_hypothetical_intent(clean):
        logger.info("dropping write %s for hypothetical statement %r", plan.tool, clean)
        return Plan(
            reply="Samajh gaya! Jab aap yeh kharcha sach me kar lein, tab batayein — main tabhi record karunga.",
            source="llm",
        )
    if is_question_intent(clean):
        logger.info("dropping write %s for question %r", plan.tool, clean)
        return Plan(
            reply="Main transaction record nahi kar raha hoon kyunki aap puch rahe the. Dashboard ya spending check karni ho toh batayein!",
            source="llm",
        )

    if _HAS_NUMBER.search(clean):
        return plan

    logger.info("dropping ungrounded %s for %r", plan.tool, clean)
    return Plan(reply=_ask_for_amount(plan.tool), source="llm")


#: The model is not a financial adviser, and must not pretend to be one.
_CANT_ADVISE = (
    "Main purchase advice nahi de sakta (I can't advise on purchases), par agar aap kharidte hain toh main use record zaroor kar dunga."
)


_HAS_NUMBER = re.compile(r"\d|[₹]|\b(?:rs|inr|rupees|k)\b", re.I)


def _ask_for_amount(tool: str) -> str:
    if tool == "propose_goal":
        return "Aap kiske liye save karna chahte hain aur kitna target amount? (How much target amount) Mujhe bataiye, main goal bana dunga."
    if tool == "propose_budget":
        return "Kaunsi category ke liye kitna budget set karna chahte hain?"
    if tool == "propose_goal_contribution":
        return "Aap kitna amount add karna chahte hain? / How much amount?"
    return "Kitna kharch hua aur kiske liye tha, bataiye? / How much was spent?"


async def execute(ctx: Ctx, plan: Plan) -> ToolResult:
    if plan.tool == "guide_language":
        return ToolResult(
            [cards.quick_replies(["Hinglish", "English", "हिंदी"])],
            "Aap mujhse kis language me baat karna pasand karenge? / In which language are you comfortable talking?",
            None,
        )
    if plan.tool == "guide_goal":
        return ToolResult(
            [cards.quick_replies(["save 30000 for Goa trip", "save 50000 for Emergency Fund", "save 20000 for Laptop"])],
            "Aap kiske liye aur kitna save karna chahte hain? Jaise: “save 30000 for Goa trip” ya neeche select karein:",
            None,
        )
    if plan.tool == "guide_expense":
        return ToolResult(
            [cards.quick_replies(["spent 450 on groceries at dmart", "sabzi 200", "chai 50", "petrol 1500"])],
            "Apna kharcha batayein! Jaise: “spent 450 on groceries at dmart”, “sabzi 200”, ya neeche tap karein:",
            None,
        )
    if plan.tool == "ask_amount":
        category = plan.arguments.get("category")
        detail = plan.arguments.get("detail")
        target = detail or (category.lower() if category else "is par")
        summary = f"{target} par kitna kharch hua? Amount bataiye:"
        chips = [f"spent 500 on {target}", f"spent 1000 on {target}", f"spent 2000 on {target}", f"spent 5000 on {target}"]
        return ToolResult(
            [cards.quick_replies(chips)],
            summary,
            None,
        )
    if plan.tool == "ask_income_amount":
        return ToolResult(
            [cards.quick_replies(["salary aaya 50000", "received 25000", "received 10000"])],
            "Kitni income aayi? Amount bataiye:",
            None,
        )

    if not plan.tool:
        text = plan.reply or (
            "Main aapke kharche log kar sakta hoon, dashboard dikha sakta hoon aur goals track kar sakta hoon. "
            "Try karein: “spent 200 on chai”."
        )
        chips = plan.chips or ["spent 450 on groceries", "save 30000 for Goa trip", "Show dashboard", "Add expense"]
        extra = [cards.quick_replies(chips)]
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
            f"Yeh nahi ho paya: {exc}",
            plan.tool,
        )
    except Exception:
        logger.exception("tool failed: %s", plan.tool)
        return ToolResult(
            [], "Kuch gadbad ho gayi. Kuch bhi save nahi hua.", plan.tool
        )
