from __future__ import annotations

import uuid
from datetime import date

POINTS_PER_100_RUPEES = 10_000  # 100 rupees in paise
DAILY_CONTRIBUTION_CAP_MINOR = 5_000_000  # 50,000 rupees
MILESTONES = (25, 50, 75)
MILESTONE_POINTS = {25: 50, 50: 100, 75: 150}
MILESTONE_BADGES = {25: "goal_25", 50: "goal_50", 75: "goal_75"}
ACHIEVED_POINTS = 300


async def award(
    conn,
    user_id: uuid.UUID,
    *,
    kind: str,
    ref_key: str,
    points: int,
    badge: str | None = None,
    goal_id: int | None = None,
) -> dict | None:
    """Insert one reward exactly once. Returns the event, or None if it existed."""
    cur = await conn.execute(
        """insert into reward_events (user_id, kind, ref_key, points, badge, goal_id)
           values (%s, %s, %s, %s, %s, %s)
           on conflict (user_id, kind, ref_key) do nothing
           returning id, kind, points, badge""",
        (str(user_id), kind, ref_key, points, badge, goal_id),
    )
    row = await cur.fetchone()
    if row is None:
        return None
    if points:
        await conn.execute(
            "update profiles set points_total = points_total + %s where id = %s",
            (points, str(user_id)),
        )
    return {
        "kind": row["kind"],
        "points": row["points"],
        "badge": row["badge"],
    }


async def contribution_points(
    conn,
    user_id: uuid.UUID,
    *,
    contribution_id: int,
    goal_id: int,
    amount_minor: int,
    prior_today_minor: int,
) -> dict | None:
    if amount_minor <= 0:
        return None
    eligible = max(
        0, min(amount_minor, DAILY_CONTRIBUTION_CAP_MINOR - prior_today_minor)
    )
    points = eligible // POINTS_PER_100_RUPEES
    if points <= 0:
        return None
    return await award(
        conn,
        user_id,
        kind="contribution_points",
        ref_key=f"contribution:{contribution_id}",
        points=points,
        goal_id=goal_id,
    )


async def goal_rewards(conn, user_id: uuid.UUID, goal_id: int) -> list[dict]:
    cur = await conn.execute(
        """select id, name, target_minor, status from goals
            where user_id = %s and id = %s""",
        (str(user_id), goal_id),
    )
    goal = await cur.fetchone()
    if goal is None:
        return []

    cur = await conn.execute(
        """select coalesce(sum(amount_minor), 0)::bigint as total
             from goal_contributions where user_id = %s and goal_id = %s""",
        (str(user_id), goal_id),
    )
    total = int((await cur.fetchone())["total"])
    target = int(goal["target_minor"])
    events: list[dict] = []

    for pct in MILESTONES:
        if total >= target * pct / 100:
            event = await award(
                conn,
                user_id,
                kind="goal_milestone",
                ref_key=f"goal:{goal_id}:milestone:{pct}",
                points=MILESTONE_POINTS[pct],
                badge=MILESTONE_BADGES[pct],
                goal_id=goal_id,
            )
            if event:
                events.append(event)

    if total >= target and goal["status"] == "active":
        await conn.execute(
            """update goals set status = 'achieved', achieved_at = now()
                 where user_id = %s and id = %s""",
            (str(user_id), goal_id),
        )
        event = await award(
            conn,
            user_id,
            kind="goal_achieved",
            ref_key=f"goal:{goal_id}:achieved",
            points=ACHIEVED_POINTS,
            badge="goal_done",
            goal_id=goal_id,
        )
        if event:
            events.append(event)

    return events


async def weekly_saver(
    conn, user_id: uuid.UUID, *, week_key: str, saved_minor: int
) -> dict | None:
    """Called by the weekly worker when a week closes."""
    if saved_minor <= 0:
        return None
    return await award(
        conn,
        user_id,
        kind="weekly_saver",
        ref_key=f"week:{week_key}",
        points=50,
    )


async def budget_keeper(
    conn, user_id: uuid.UUID, *, month_key: str, kept: bool
) -> dict | None:
    if not kept:
        return None
    return await award(
        conn,
        user_id,
        kind="budget_keeper",
        ref_key=f"month:{month_key}",
        points=100,
        badge="budget_keeper",
    )


async def unseen(conn, user_id: uuid.UUID) -> list[dict]:
    cur = await conn.execute(
        """select id, kind, points, badge, goal_id, created_at
             from reward_events
            where user_id = %s and seen_at is null
            order by created_at""",
        (str(user_id),),
    )
    return [dict(row) for row in await cur.fetchall()]


async def mark_seen(conn, user_id: uuid.UUID) -> None:
    await conn.execute(
        "update reward_events set seen_at = now() where user_id = %s and seen_at is null",
        (str(user_id),),
    )
