from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ..db import user_tx
from ..domain import insights
from ..domain.goals import add_contribution, create_goal, get_goal
from ..domain.models import load_profile
from .deps import bad_request, current_user_id, not_found

router = APIRouter(prefix="/goals", tags=["goals"])


class GoalIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    target_minor: int = Field(gt=0)
    target_date: date | None = None
    planned_weekly_minor: int | None = Field(default=None, gt=0)


class GoalPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    target_minor: int | None = Field(default=None, gt=0)
    target_date: date | None = None
    planned_weekly_minor: int | None = Field(default=None, gt=0)
    status: str | None = Field(default=None, pattern="^(active|achieved|archived)$")


class ContributionIn(BaseModel):
    amount_minor: int
    on: date | None = None
    note: str | None = Field(default=None, max_length=500)


@router.get("")
async def list_goals(request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        rows = await insights.goal_rows(conn, user_id, profile.today())
    return {"items": rows}


@router.post("")
async def new_goal(body: GoalIn, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        goal = await create_goal(
            conn,
            user_id,
            name=body.name.strip(),
            target_minor=body.target_minor,
            target_date=body.target_date,
            weekly_minor=body.planned_weekly_minor,
        )
    return goal


@router.get("/{goal_id}")
async def read_goal(goal_id: int, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        goal = await get_goal(conn, user_id, goal_id)
    if goal is None:
        raise not_found("Goal not found.")
    return goal


@router.patch("/{goal_id}")
async def patch_goal(goal_id: int, body: GoalPatch, request: Request):
    user_id = await current_user_id(request)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise bad_request("Nothing to change.")
    allowed = {"name", "target_minor", "target_date", "planned_weekly_minor", "status"}
    sets = [f"{key} = %s" for key in changes if key in allowed]
    values = [changes[key] for key in changes if key in allowed]
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            f"""update goals set {', '.join(sets)}
                 where user_id = %s and id = %s
                 returning id""",
            [*values, str(user_id), goal_id],
        )
        if await cur.fetchone() is None:
            raise not_found("Goal not found.")
        goal = await get_goal(conn, user_id, goal_id)
    return goal


@router.delete("/{goal_id}")
async def archive_goal(goal_id: int, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            """update goals set status = 'archived'
                where user_id = %s and id = %s and status <> 'archived'
                returning id""",
            (str(user_id), goal_id),
        )
        if await cur.fetchone() is None:
            raise not_found("Goal not found or already archived.")
    return {"ok": True}


@router.post("/{goal_id}/contributions")
async def contribute(goal_id: int, body: ContributionIn, request: Request):
    user_id = await current_user_id(request)
    if body.amount_minor == 0:
        raise bad_request("The amount can't be zero.")
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        goal = await get_goal(conn, user_id, goal_id)
        if goal is None:
            raise not_found("Goal not found.")
        result = await add_contribution(
            conn,
            user_id,
            goal_id=goal_id,
            amount_minor=body.amount_minor,
            on=body.on or profile.today(),
            note=body.note,
        )
        updated = await get_goal(conn, user_id, goal_id)
        earmarked = await insights.earmarked_minor(conn, user_id)
        liquid = await insights.liquid_minor(conn, user_id)

    return {
        "goal": updated,
        "contribution_id": result["contribution_id"],
        "events": result["events"],
        "points": result["points"],
        "earmarked_minor": earmarked,
        "liquid_minor": liquid,
        "earmarked_warning": insights.earmark_warning(earmarked, liquid),
    }
