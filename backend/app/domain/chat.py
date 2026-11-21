from __future__ import annotations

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
    cur = await conn.execute(
        """insert into chat_messages
             (user_id, role, content, ui_blocks, tool_name, tool_calls, unhandled)
           values (%s, %s, %s, %s, %s, %s, %s)
           returning id""",
        (
            str(user_id),
            role,
            content,
            jsonb(cards) if cards else None,
            tool_name,
            jsonb(tool_calls) if tool_calls else None,
            unhandled,
        ),
    )
    return (await cur.fetchone())["id"]


async def history(
    conn, user_id: uuid.UUID, *, before: int | None = None, limit: int = 50
) -> list[dict]:
    where = ["user_id = %s"]
    params: list = [str(user_id)]
    if before is not None:
        where.append("id < %s")
        params.append(before)
    params.append(max(1, min(limit, 200)))
    cur = await conn.execute(
        f"""select id, role, content, ui_blocks, tool_name, unhandled, created_at
              from chat_messages
             where {' and '.join(where)}
             order by id desc
             limit %s""",
        params,
    )
    rows = [_message(row) for row in await cur.fetchall()]
    rows.reverse()
    return rows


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
