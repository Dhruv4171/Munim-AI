from __future__ import annotations

import uuid
from datetime import date

from app.agent.context import Snapshot
from app.agent.prompts import system_prompt
from app.domain.models import Profile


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
        categories=["Groceries"],
        accounts=["Cash"],
        goals=["Goa trip"],
    )


def test_system_prompt_renders():
    """Regression: a stray {"reply": ...} in the f-string raised
    ValueError at request time instead of building the prompt."""
    text = system_prompt(_snapshot())
    assert "You are the intent router for Munim" in text
    assert "Groceries" in text
    assert "Goa trip" in text
    assert date(2026, 11, 21).isoformat() in text or "20" in text


def test_system_prompt_instructs_the_small_model_not_to_hallucinate_writes():
    text = system_prompt(_snapshot())
    assert "Never call a propose_* tool unless" in text
    # JSON braces must survive as literal braces, not format specs
    assert '{"reply": "..."}' in text
