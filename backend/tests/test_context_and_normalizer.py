from __future__ import annotations

import uuid
from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest
from app.agent.loop import decide
from app.agent.normalizer import normalize_text
from app.agent.parser import parse_entry
from app.agent.context import Snapshot
from app.domain.models import Profile

TODAY = date(2026, 11, 21)


def _mock_snapshot() -> Snapshot:
    profile = Profile(
        id=uuid.uuid4(),
        email="test@munim.ai",
        display_name="Tester",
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
        categories=["Groceries", "Dining", "Transport"],
        accounts=["Cash", "Bank"],
        goals=["Goa Trip"],
        month_spent_minor=1000000,
    )


def test_normalizer_colloquial_numbers():
    assert normalize_text("dedh lakh save karna hai") == "1.5 lakh save karna hai"
    assert normalize_text("dhai lakh ka budget") == "2.5 lakh ka budget"
    assert normalize_text("dedh hazar petrol") == "1500 petrol"
    assert normalize_text("dhai hazar groceries") == "2500 groceries"
    assert normalize_text("dedh sau chai") == "150 chai"
    assert normalize_text("dhai sau coffee") == "250 coffee"


def test_normalizer_spelling_corrections():
    assert normalize_text("aaj ka karcha 200") == "aaj ka kharcha 200"
    assert normalize_text("slary aayi 50000") == "salary aayi 50000"
    assert normalize_text("500 petroll") == "500 petrol"
    assert normalize_text("grocrey 450") == "groceries 450"
    assert normalize_text("restrant bill 1200") == "restaurant bill 1200"
    assert normalize_text("bijlee bill 1500") == "bijli bill 1500"


@pytest.mark.asyncio
async def test_contextual_cancellation():
    user_id = uuid.uuid4()
    snapshot = _mock_snapshot()

    # Mock conn
    conn = AsyncMock()

    # 1. Simulate active pending draft
    pending_row = {
        "id": 101,
        "action": "create_transaction",
        "args": {
            "type": "expense",
            "amount_minor": 50000,
            "category": "Groceries",
            "account": "Cash",
            "txn_date": "2026-11-21",
        },
    }

    # Mock execute return
    cur_pending = MagicMock()
    cur_pending.fetchone = AsyncMock(return_value=pending_row)
    cur_reject = MagicMock()
    cur_reject.fetchone = AsyncMock(return_value={"id": 101})

    conn.execute = AsyncMock(side_effect=[cur_pending, cur_reject])

    plan = await decide("Isko cancel kar do", snapshot, conn=conn, user_id=user_id)
    assert plan is not None
    assert plan.tool is None
    assert "cancel" in plan.reply.lower()


@pytest.mark.asyncio
async def test_contextual_amount_update_make_it_700():
    user_id = uuid.uuid4()
    snapshot = _mock_snapshot()

    conn = AsyncMock()

    # Simulate active pending draft for ₹500 groceries
    pending_row = {
        "id": 101,
        "action": "create_transaction",
        "args": {
            "type": "expense",
            "amount_minor": 50000,
            "category": "Groceries",
            "account": "Cash",
            "txn_date": "2026-11-21",
        },
    }

    cur_pending = MagicMock()
    cur_pending.fetchone = AsyncMock(return_value=pending_row)
    cur_reject = MagicMock()
    cur_reject.fetchone = AsyncMock(return_value={"id": 101})

    conn.execute = AsyncMock(side_effect=[cur_pending, cur_reject])

    # User says: "Actually, make it 700"
    plan = await decide("Actually, make it 700", snapshot, conn=conn, user_id=user_id)
    assert plan is not None
    assert plan.tool == "propose_transaction"
    assert plan.arguments["amount"] == 700.0
    assert plan.arguments["category"] == "Groceries"
    assert "update karke ₹700" in plan.reply


@pytest.mark.asyncio
async def test_contextual_delta_reduction():
    user_id = uuid.uuid4()
    snapshot = _mock_snapshot()

    conn = AsyncMock()

    # Simulate active pending draft for ₹500 groceries
    pending_row = {
        "id": 101,
        "action": "create_transaction",
        "args": {
            "type": "expense",
            "amount_minor": 50000,
            "category": "Groceries",
            "account": "Cash",
            "txn_date": "2026-11-21",
        },
    }

    cur_pending = MagicMock()
    cur_pending.fetchone = AsyncMock(return_value=pending_row)
    cur_reject = MagicMock()
    cur_reject.fetchone = AsyncMock(return_value={"id": 101})

    conn.execute = AsyncMock(side_effect=[cur_pending, cur_reject])

    # User says: "Pichle wale expense ko 100 kam kar"
    plan = await decide("Pichle wale expense ko 100 kam kar", snapshot, conn=conn, user_id=user_id)
    assert plan is not None
    assert plan.tool == "propose_transaction"
    assert plan.arguments["amount"] == 400.0  # 500 - 100 = 400
    assert plan.arguments["category"] == "Groceries"
    assert "₹400" in plan.reply

