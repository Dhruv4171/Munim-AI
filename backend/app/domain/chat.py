from __future__ import annotations

import time
import uuid

from .jsonb import jsonb


def _message(row) -> dict:
    return {
        "id": row["id"],
        "role": row["role"],
        "content": row["content"],
        "cards": row["ui_blocks"] or [],
        "tool_name": row["tool_name"],
        "unhandled": row["unhandled"],
        "created_at": row["created_at"].isoformat(),
    }


async def add_message(
    conn,
    user_id: uuid.UUID,
    *,
    role: str,
    content: str | None = None,
    cards: list[dict] | None = None,
    tool_name: str | None = None,
    tool_calls: dict | None = None,
    unhandled: bool = False,
) -> int:
    """Chat saving removed: returns synthetic ephemeral ID without saving to DB."""
    return int(time.time() * 1000)


async def history(
    conn, user_id: uuid.UUID, *, before: int | None = None, limit: int = 50
) -> list[dict]:
    """Chat saving removed: returns empty history."""
    return []


async def recent_turns(
    conn, user_id: uuid.UUID, limit: int = 6
) -> list[dict]:
    """Recent user/assistant text, oldest first, for model context."""
    cur = await conn.execute(
        """select role, content from chat_messages
            where user_id = %s and content is not null
            order by id desc limit %s""",
        (str(user_id), limit),
    )
    rows = [dict(row) for row in await cur.fetchall()]
    rows.reverse()
    return rows
