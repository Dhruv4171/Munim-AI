from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Request

from ..db import user_tx
from ..domain import insights
from ..domain.models import load_profile
from ..domain.periods import period_bounds
from .deps import current_user_id

router = APIRouter(prefix="/insights", tags=["insights"])


@router.get("/dashboard")
async def dashboard(
    request: Request,
    period: str = "this_month",
    from_date: date | None = None,
    to_date: date | None = None,
):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        return await insights.dashboard(conn, profile, period, from_date, to_date)


@router.get("/by-category")
async def by_category(
    request: Request,
    period: str = "this_month",
    from_date: date | None = None,
    to_date: date | None = None,
    type: str = "expense",
    top_n: int = 6,
):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        bounds = period_bounds(
            period,
            week_starts_on=profile.week_starts_on,
            month_start_day=profile.month_start_day,
            today=profile.today(),
            from_date=from_date,
            to_date=to_date,
        )
        return await insights.by_category(
            conn, user_id, bounds, type, max(1, min(top_n, 10))
        )


@router.get("/savings")
async def savings(request: Request, period: str = "this_month"):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        return await insights.savings_summary(conn, profile, period)


@router.get("/budgets")
async def budgets(request: Request, period: str = "this_month"):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        bounds = period_bounds(
            period,
            week_starts_on=profile.week_starts_on,
            month_start_day=profile.month_start_day,
            today=profile.today(),
        )
        return await insights.budget_status(conn, user_id, bounds)


@router.get("/calendar")
async def calendar(
    request: Request,
    month: str | None = None,
):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        today = profile.today()
        year = today.year
        m = today.month

        if month:
            # Format expected: YYYY-MM
            try:
                parts = month.split("-")
                year = int(parts[0])
                m = int(parts[1])
            except Exception:
                pass

        return await insights.calendar_month(conn, profile, year, m)
