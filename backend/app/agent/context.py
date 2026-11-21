from __future__ import annotations

import uuid
from dataclasses import dataclass

from ..domain.goals import list_goal_names
from ..domain.models import Profile, load_profile


@dataclass
class Snapshot:
    profile: Profile
    categories: list[str]
    accounts: list[str]
    goals: list[str]


async def load_snapshot(conn, user_id: uuid.UUID) -> Snapshot:
    profile = await load_profile(conn, user_id)

    cur = await conn.execute(
        """select name from categories
            where user_id = %s and is_archived = false order by name""",
        (str(user_id),),
    )
    categories = [row["name"] for row in await cur.fetchall()]

    cur = await conn.execute(
        """select name from accounts
            where user_id = %s and is_archived = false order by id""",
        (str(user_id),),
    )
    accounts = [row["name"] for row in await cur.fetchall()]

    return Snapshot(
        profile=profile,
        categories=categories,
        accounts=accounts,
        goals=await list_goal_names(conn, user_id),
    )
