from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

from ..config import settings
from ..db import user_tx
from ..domain.models import load_profile
from ..domain.usage import today_summary
from .deps import bad_request, current_user_id
from .sse import profile_json

router = APIRouter(tags=["me"])


class ProfilePatch(BaseModel):
    display_name: str | None = Field(default=None, max_length=80)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    timezone: str | None = Field(default=None, max_length=64)
    week_starts_on: int | None = Field(default=None, ge=0, le=6)
    month_start_day: int | None = Field(default=None, ge=1, le=28)
    monthly_income_minor: int | None = Field(default=None, ge=0)
    spending_budget_minor: int | None = Field(default=None, ge=0)


class ConsentIn(BaseModel):
    kind: str
    version: str


@router.get("/me")
async def get_me(request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
    return profile_json(profile)


@router.patch("/me")
async def patch_me(body: ProfilePatch, request: Request):
    user_id = await current_user_id(request)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        async with user_tx(user_id) as conn:
            return profile_json(await load_profile(conn, user_id))

    if "timezone" in changes:
        try:
            from zoneinfo import ZoneInfo

            ZoneInfo(changes["timezone"])
        except Exception as exc:
            raise bad_request("Unknown time zone.") from exc

    allowed = {
        "display_name",
        "currency",
        "timezone",
        "week_starts_on",
        "month_start_day",
        "monthly_income_minor",
        "spending_budget_minor",
    }
    sets = [f"{key} = %s" for key in changes if key in allowed]
    values = [changes[key] for key in changes if key in allowed]

    async with user_tx(user_id) as conn:
        await conn.execute(
            f"update profiles set {', '.join(sets)} where id = %s",
            [*values, str(user_id)],
        )
        profile = await load_profile(conn, user_id)
    return profile_json(profile)


@router.get("/onboarding")
async def onboarding(request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
    return {
        "step": profile.onboarding_step,
        "done": profile.onboarding_step == "done",
    }


@router.post("/me/consents")
async def accept_consent(body: ConsentIn, request: Request):
    if body.kind not in ("privacy_policy", "terms", "ai_processing"):
        raise bad_request("Unknown consent kind.")
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        await conn.execute(
            """insert into consents (user_id, kind, version) values (%s, %s, %s)""",
            (str(user_id), body.kind, body.version),
        )
        if body.kind == "ai_processing":
            await conn.execute(
                "update profiles set onboarding_step = 'income' where id = %s and onboarding_step = 'consent'",
                (str(user_id),),
            )
    return {"ok": True}


@router.get("/usage")
async def usage(request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        data = await today_summary(
            conn, user_id, profile.today(), settings.daily_llm_requests
        )
    return data


@router.get("/me/export")
async def export(request: Request):
    """A JSON snapshot of everything the user owns."""
    user_id = await current_user_id(request)
    tables = {
        "profile": "select * from profiles where id = %s",
        "accounts": "select * from accounts where user_id = %s",
        "categories": "select * from categories where user_id = %s",
        "transactions": "select * from transactions where user_id = %s",
        "budgets": "select * from budgets where user_id = %s",
        "goals": "select * from goals where user_id = %s",
        "goal_contributions": "select * from goal_contributions where user_id = %s",
        "reward_events": "select * from reward_events where user_id = %s",
        "chat_messages": "select * from chat_messages where user_id = %s",
        "pending_actions": "select * from pending_actions where user_id = %s",
        "consents": "select * from consents where user_id = %s",
    }
    out: dict = {}
    async with user_tx(user_id) as conn:
        for name, sql in tables.items():
            cur = await conn.execute(sql, (str(user_id),))
            out[name] = [dict(row) for row in await cur.fetchall()]
    out["exported_on"] = date.today().isoformat()
    return out


@router.delete("/me")
async def delete_me(request: Request, response: Response):
    """Soft-delete the profile; identities are released by resolve_user."""
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        await conn.execute(
            "update profiles set deleted_at = now() where id = %s", (str(user_id),)
        )
    response.delete_cookie(settings.cookie_name, path="/")
    return {"ok": True}
