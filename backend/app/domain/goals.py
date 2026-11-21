from __future__ import annotations

import uuid
from datetime import date

from . import rewards


async def list_goal_names(conn, user_id: uuid.UUID) -> list[str]:
    cur = await conn.execute(
        """select name from goals
            where user_id = %s and status <> 'archived' order by created_at""",
        (str(user_id),),
    )
    return [row["name"] for row in await cur.fetchall()]


async def find_goal(conn, user_id: uuid.UUID, name: str) -> dict | None:
    cur = await conn.execute(
        """select id, name, target_minor, target_date, planned_weekly_minor, status
             from goals
            where user_id = %s and status <> 'archived'
            order by created_at""",
        (str(user_id),),
    )
    rows = await cur.fetchall()
    key = name.strip().lower()
    for row in rows:
        if row["name"].lower() == key:
            return dict(row)
    for row in rows:
        lowered = row["name"].lower()
        if key in lowered or lowered in key:
            return dict(row)
    return None


async def create_goal(
    conn,
    user_id: uuid.UUID,
    *,
    name: str,
    target_minor: int,
    target_date: date | None = None,
    weekly_minor: int | None = None,
) -> dict:
    cur = await conn.execute(
        """insert into goals (user_id, name, target_minor, target_date, planned_weekly_minor)
           values (%s, %s, %s, %s, %s)
           returning id, name, target_minor, target_date, planned_weekly_minor, status""",
        (str(user_id), name, target_minor, target_date, weekly_minor),
    )
    row = await cur.fetchone()
    return {
        **dict(row),
        "saved_minor": 0,
        "progress_pct": 0.0,
        "on_track": None,
        "pace_weekly_minor": 0,
        "required_weekly_minor": weekly_minor,
    }


async def add_contribution(
    conn,
    user_id: uuid.UUID,
    *,
    goal_id: int,
    amount_minor: int,
    on: date,
    note: str | None = None,
) -> dict:
    cur = await conn.execute(
        """select coalesce(sum(amount_minor), 0)::bigint as prior
             from goal_contributions
            where user_id = %s and contributed_on = %s and amount_minor > 0""",
        (str(user_id), on),
    )
    prior_today = int((await cur.fetchone())["prior"])

    cur = await conn.execute(
        """insert into goal_contributions (user_id, goal_id, amount_minor, contributed_on, note)
           values (%s, %s, %s, %s, %s)
           returning id""",
        (str(user_id), goal_id, amount_minor, on, note),
    )
    contribution_id = (await cur.fetchone())["id"]

    cur = await conn.execute(
        """select coalesce(sum(amount_minor), 0)::bigint as total
             from goal_contributions where user_id = %s and goal_id = %s""",
        (str(user_id), goal_id),
    )
    total = int((await cur.fetchone())["total"])

    events: list[dict] = []
    points_event = await rewards.contribution_points(
        conn,
        user_id,
        contribution_id=contribution_id,
        goal_id=goal_id,
        amount_minor=amount_minor,
        prior_today_minor=prior_today,
    )
    if points_event:
        events.append(points_event)
    events.extend(await rewards.goal_rewards(conn, user_id, goal_id))

    return {
        "contribution_id": contribution_id,
        "total_minor": total,
        "events": events,
        "points": sum(event["points"] for event in events),
    }


async def get_goal(conn, user_id: uuid.UUID, goal_id: int) -> dict | None:
    cur = await conn.execute(
        """select g.id, g.name, g.target_minor, g.target_date, g.planned_weekly_minor, g.status,
                  coalesce(sum(gc.amount_minor), 0)::bigint as saved_minor
             from goals g
             left join goal_contributions gc
               on gc.goal_id = g.id and gc.user_id = g.user_id
            where g.user_id = %s and g.id = %s
            group by g.id""",
        (str(user_id), goal_id),
    )
    row = await cur.fetchone()
    if row is None:
        return None
    saved = int(row["saved_minor"])
    target = int(row["target_minor"])
    return {
        **dict(row),
        "saved_minor": saved,
        "progress_pct": round(min(100.0, saved / target * 100), 1) if target else 0.0,
        "target_date": row["target_date"].isoformat() if row["target_date"] else None,
    }
