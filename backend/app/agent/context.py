from __future__ import annotations

import uuid
from dataclasses import dataclass

from ..domain.goals import list_goal_names
from ..domain.models import Profile, load_profile
from ..domain.periods import period_bounds


@dataclass
class Snapshot:
    profile: Profile
    categories: list[str]
    accounts: list[str]
    goals: list[str]
    month_spent_minor: int = 0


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

    month = period_bounds(
        "this_month",
        week_starts_on=profile.week_starts_on,
        month_start_day=profile.month_start_day,
        today=profile.today(),
    )
    cur = await conn.execute(
        """select coalesce(sum(amount_minor), 0)::bigint as spent_minor
             from transactions
            where user_id = %s and deleted_at is null and type = 'expense'
              and txn_date >= %s and txn_date < %s""",
        (str(user_id), month.start, month.end),
    )
    row = await cur.fetchone()
    spent_minor = int(row["spent_minor"]) if row else 0

    return Snapshot(
        profile=profile,
        categories=categories,
        accounts=accounts,
        goals=await list_goal_names(conn, user_id),
        month_spent_minor=spent_minor,
    )
