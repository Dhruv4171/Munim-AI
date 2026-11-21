from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ..db import user_tx
from ..domain.categories import resolve_category
from ..domain.models import load_profile
from ..domain.periods import period_bounds
from .deps import bad_request, current_user_id, not_found

router = APIRouter(prefix="/budgets", tags=["budgets"])


class BudgetIn(BaseModel):
    category: str | None = None
    category_id: int | None = None
    amount_minor: int = Field(ge=0)
    month: str | None = None  # YYYY-MM; defaults to the current month


def _month(value: str | None, fallback: date) -> date:
    if not value:
        return fallback.replace(day=1)
    try:
        if len(value) == 7:
            return date.fromisoformat(f"{value}-01")
        return date.fromisoformat(value).replace(day=1)
    except ValueError as exc:
        raise bad_request("Month must be YYYY-MM.") from exc


@router.get("")
async def list_budgets(request: Request, month: str | None = None):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        label = _month(month, profile.today())
        cur = await conn.execute(
            """select distinct on (b.category_id)
                      b.id, b.category_id, c.name as category,
                      b.amount_minor, b.effective_month
                 from budgets b
                 join categories c on c.id = b.category_id and c.user_id = b.user_id
                where b.user_id = %s and b.effective_month <= %s
                order by b.category_id, b.effective_month desc""",
            (str(user_id), label),
        )
        rows = [
            {
                "id": row["id"],
                "category_id": row["category_id"],
                "category": row["category"],
                "amount_minor": int(row["amount_minor"]),
                "effective_month": row["effective_month"].isoformat(),
            }
            for row in await cur.fetchall()
        ]
    return {"month": label.isoformat()[:7], "items": rows}


@router.put("")
async def set_budget(body: BudgetIn, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        label = _month(body.month, profile.today())
        if body.category_id:
            category_id, category_name = body.category_id, None
        else:
            category_id, category_name = await resolve_category(
                conn, user_id, "expense", body.category
            )
        cur = await conn.execute(
            """insert into budgets (user_id, category_id, amount_minor, effective_month)
               values (%s, %s, %s, %s)
               on conflict (user_id, category_id, effective_month)
               do update set amount_minor = excluded.amount_minor
               returning id, category_id, amount_minor, effective_month""",
            (str(user_id), category_id, body.amount_minor, label),
        )
        row = await cur.fetchone()
        if category_name is None:
            name = await conn.execute(
                "select name from categories where user_id = %s and id = %s",
                (str(user_id), category_id),
            )
            found = await name.fetchone()
            category_name = found["name"] if found else None
    return {
        "id": row["id"],
        "category_id": row["category_id"],
        "category": category_name,
        "amount_minor": int(row["amount_minor"]),
        "effective_month": row["effective_month"].isoformat(),
    }


@router.delete("/{budget_id}")
async def delete_budget(budget_id: int, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            "delete from budgets where user_id = %s and id = %s returning id",
            (str(user_id), budget_id),
        )
        if await cur.fetchone() is None:
            raise not_found("Budget not found.")
    return {"ok": True}
