from __future__ import annotations

import uuid
from datetime import date


async def requests_today(conn, user_id: uuid.UUID, day: date) -> int:
    cur = await conn.execute(
        """select coalesce(sum(requests), 0)::int as total
             from usage_ledger where user_id = %s and day = %s""",
        (str(user_id), day),
    )
    return int((await cur.fetchone())["total"])


async def record(
    conn,
    user_id: uuid.UUID,
    *,
    day: date,
    model: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
) -> None:
    await conn.execute(
        """insert into usage_ledger
             (user_id, day, model, requests, input_tokens, output_tokens)
           values (%s, %s, %s, 1, %s, %s)
           on conflict (user_id, day, model) do update
              set requests = usage_ledger.requests + 1,
                  input_tokens = usage_ledger.input_tokens + excluded.input_tokens,
                  output_tokens = usage_ledger.output_tokens + excluded.output_tokens""",
        (str(user_id), day, model, input_tokens, output_tokens),
    )


async def today_summary(
    conn, user_id: uuid.UUID, day: date, quota: int
) -> dict:
    cur = await conn.execute(
        """select model, requests, input_tokens, output_tokens
             from usage_ledger where user_id = %s and day = %s
            order by model""",
        (str(user_id), day),
    )
    rows = [dict(row) for row in await cur.fetchall()]
    used = sum(row["requests"] for row in rows)
    return {
        "day": day.isoformat(),
        "quota": quota,
        "requests": used,
        "remaining": max(0, quota - used),
        "by_model": rows,
    }
