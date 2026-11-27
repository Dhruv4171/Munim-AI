"""Analytics and financial insights business service."""
from __future__ import annotations

from datetime import date
from typing import Any

from app.domain.models import Profile
from app.domain import insights


class AnalyticsService:
    """Computes financial dashboard KPIs, calendar aggregations, and category breakdowns."""

    @staticmethod
    async def get_dashboard(
        conn,
        profile: Profile,
        period_key: str = "this_month",
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> dict[str, Any]:
        """Returns the full financial dashboard payload with 5 KPI cards."""
        return await insights.dashboard(conn, profile, period_key, from_date, to_date)

    @staticmethod
    async def get_calendar_month(
        conn,
        profile: Profile,
        year: int,
        month: int,
    ) -> dict[str, Any]:
        """Returns the calendar month grid and day breakdowns."""
        return await insights.calendar_month(conn, profile, year, month)

    @staticmethod
    async def get_spending_by_category(
        conn,
        profile: Profile,
        period_key: str = "this_month",
        entry_type: str = "expense",
        top_n: int = 5,
    ) -> dict[str, Any]:
        """Returns top spending or income categories."""
        period = insights.period_bounds(
            period_key,
            week_starts_on=profile.week_starts_on,
            month_start_day=profile.month_start_day,
            today=profile.today(),
        )
        return await insights.by_category(conn, profile.id, period, entry_type, top_n)

