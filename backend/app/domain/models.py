from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Profile:
    id: uuid.UUID
    email: str
    display_name: str | None
    currency: str
    timezone: str
    week_starts_on: int
    month_start_day: int
    monthly_income_minor: int | None
    onboarding_step: str
    points_total: int
    spending_budget_minor: int | None = None
    preferred_language: str = "hinglish"

    def today(self) -> date:
        return datetime.now(ZoneInfo(self.timezone)).date()


async def load_profile(conn, user_id: uuid.UUID) -> Profile:
    cur = await conn.execute(
        """select id, email, display_name, currency, timezone, week_starts_on,
                  month_start_day, monthly_income_minor, spending_budget_minor,
                  preferred_language, onboarding_step, points_total
             from profiles where id = %s""",
        (str(user_id),),
    )
    row = await cur.fetchone()
    if row is None:
        raise LookupError("profile not found")
    return Profile(**row)
