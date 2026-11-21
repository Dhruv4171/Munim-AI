from __future__ import annotations

from fastapi import APIRouter, Request

from ..db import user_tx
from ..domain import rewards
from ..domain.insights import rewards_summary
from ..domain.models import load_profile
from .deps import current_user_id

router = APIRouter(prefix="/rewards", tags=["rewards"])


@router.get("")
async def get_rewards(request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        data = await rewards_summary(conn, user_id, profile.points_total)
        unseen = await rewards.unseen(conn, user_id)
    data["unseen"] = [
        {
            "id": row["id"],
            "kind": row["kind"],
            "points": row["points"],
            "badge": row["badge"],
            "goal_id": row["goal_id"],
            "created_at": row["created_at"].isoformat(),
        }
        for row in unseen
    ]
    return data


@router.post("/seen")
async def mark_seen(request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        await rewards.mark_seen(conn, user_id)
    return {"ok": True}
