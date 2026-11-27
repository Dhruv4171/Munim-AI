from __future__ import annotations

import uuid

from .jsonb import jsonb


async def create(
    conn, user_id: uuid.UUID, action: str, args: dict
) -> int:
    cur = await conn.execute(
        """insert into pending_actions (user_id, action, args)
           values (%s, %s, %s) returning id""",
        (str(user_id), action, jsonb(args)),
    )
    return (await cur.fetchone())["id"]


async def claim(conn, user_id: uuid.UUID, pending_id: int) -> dict | None:
    """Atomically move pending -> confirmed.

    This row transition is the idempotency guard: a double tap or a retried
    request finds no pending row and gets a conflict instead of a second write.
    """
    cur = await conn.execute(
        """update pending_actions
              set status = 'confirmed', resolved_by = 'user', resolved_at = now()
            where id = %s and user_id = %s
              and status = 'pending' and expires_at > now()
            returning id, action, args""",
        (pending_id, str(user_id)),
    )
    row = await cur.fetchone()
    return dict(row) if row else None


async def reject(conn, user_id: uuid.UUID, pending_id: int) -> bool:
    cur = await conn.execute(
        """update pending_actions
              set status = 'rejected', resolved_by = 'user', resolved_at = now()
            where id = %s and user_id = %s and status = 'pending'
            returning id""",
        (pending_id, str(user_id)),
    )
    return await cur.fetchone() is not None


async def expire_stale(conn, user_id: uuid.UUID) -> None:
    await conn.execute(
        """update pending_actions set status = 'expired'
            where user_id = %s and status = 'pending' and expires_at <= now()""",
        (str(user_id),),
    )


async def get_latest_pending(conn, user_id: uuid.UUID) -> dict | None:
    """Fetch the most recent active pending action for the user, if any."""
    cur = await conn.execute(
        """select id, action, args, created_at from pending_actions
            where user_id = %s and status = 'pending' and expires_at > now()
            order by id desc limit 1""",
        (str(user_id),),
    )
    row = await cur.fetchone()
    return dict(row) if row else None
