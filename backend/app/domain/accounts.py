from __future__ import annotations

import uuid
from typing import Any


async def list_balances(conn: Any, user_id: uuid.UUID) -> list[dict]:
    """Return balance for every account owned by user_id."""
    cur = await conn.execute(
        """select account_id, name, type, balance_minor
             from account_balances where user_id = %s order by account_id""",
        (str(user_id),),
    )
    rows = await cur.fetchall()
    return [
        {
            "account_id": row["account_id"],
            "name": row["name"],
            "type": row["type"],
            "balance_minor": int(row["balance_minor"]),
        }
        for row in rows
    ]
