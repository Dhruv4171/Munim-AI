from __future__ import annotations

import uuid
from datetime import date

from .jsonb import jsonb


async def audit(
    conn,
    user_id: uuid.UUID,
    entity: str,
    entity_id: int,
    action: str,
    before: dict | None,
    after: dict | None,
    source: str,
) -> None:
    await conn.execute(
        """insert into audit_log (user_id, entity, entity_id, action, before, after, source)
           values (%s, %s, %s, %s, %s, %s, %s)""",
        (
            str(user_id),
            entity,
            entity_id,
            action,
            jsonb(before) if before is not None else None,
            jsonb(after) if after is not None else None,
            source,
        ),
    )


def _row(row) -> dict:
    return {
        "id": row["id"],
        "type": row["type"],
        "amount_minor": int(row["amount_minor"]),
        "txn_date": row["txn_date"].isoformat(),
        "payee": row["payee"],
        "note": row["note"],
        "category": row["category"],
        "account": row["account"],
        "transfer_account": row["transfer_account"],
    }


_BASE = """select t.id, t.type, t.amount_minor, t.txn_date, t.payee, t.note,
                  c.name as category, a.name as account, ta.name as transfer_account
             from transactions t
             left join categories c on c.id = t.category_id and c.user_id = t.user_id
             left join accounts a on a.id = t.account_id and a.user_id = t.user_id
             left join accounts ta on ta.id = t.transfer_account_id and ta.user_id = t.user_id"""


async def insert_transaction(
    conn,
    user_id: uuid.UUID,
    *,
    kind: str,
    amount_minor: int,
    txn_date: date,
    account_id: int,
    category_id: int | None,
    transfer_account_id: int | None = None,
    payee: str | None = None,
    note: str | None = None,
    source: str = "chat",
) -> dict:
    cur = await conn.execute(
        """insert into transactions
             (user_id, type, amount_minor, txn_date, account_id, transfer_account_id,
              category_id, payee, note, source)
           values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           returning id""",
        (
            str(user_id),
            kind,
            amount_minor,
            txn_date,
            account_id,
            transfer_account_id,
            category_id,
            payee,
            note,
            source,
        ),
    )
    row = await cur.fetchone()
    txn_id = row["id"]
    await audit(
        conn,
        user_id,
        "transaction",
        txn_id,
        "create",
        None,
        {
            "type": kind,
            "amount_minor": amount_minor,
            "txn_date": txn_date.isoformat(),
            "account_id": account_id,
            "category_id": category_id,
        },
        source,
    )
    return await get_transaction(conn, user_id, txn_id)


async def get_transaction(conn, user_id: uuid.UUID, txn_id: int) -> dict | None:
    cur = await conn.execute(
        f"""{_BASE}
            where t.user_id = %s and t.id = %s and t.deleted_at is null""",
        (str(user_id), txn_id),
    )
    row = await cur.fetchone()
    return _row(row) if row else None


async def get_latest_transaction(conn, user_id: uuid.UUID) -> dict | None:
    """Fetch the most recent committed transaction for the user, if any."""
    cur = await conn.execute(
        f"""{_BASE}
            where t.user_id = %s and t.deleted_at is null
            order by t.id desc limit 1""",
        (str(user_id),),
    )
    row = await cur.fetchone()
    return _row(row) if row else None


async def list_transactions(
    conn,
    user_id: uuid.UUID,
    start: date,
    end: date,
    *,
    kind: str | None = None,
    category: str | None = None,
    payee: str | None = None,
    query: str | None = None,
    min_minor: int | None = None,
    max_minor: int | None = None,
    limit: int = 20,
    before: tuple[date, int] | None = None,
) -> list[dict]:
    where = [
        "t.user_id = %s",
        "t.deleted_at is null",
        "t.txn_date >= %s",
        "t.txn_date < %s",
    ]
    params: list = [str(user_id), start, end]
    if kind:
        where.append("t.type = %s")
        params.append(kind)
    if category:
        where.append("c.name ilike %s")
        params.append(category)
    if payee:
        where.append("t.payee ilike %s")
        params.append(f"%{payee}%")
    if query:
        where.append("(coalesce(t.payee, '') ilike %s or coalesce(t.note, '') ilike %s)")
        params.extend([f"%{query}%", f"%{query}%"])
    if min_minor is not None:
        where.append("t.amount_minor >= %s")
        params.append(min_minor)
    if max_minor is not None:
        where.append("t.amount_minor <= %s")
        params.append(max_minor)
    if before is not None:
        where.append("(t.txn_date, t.id) < (%s, %s)")
        params.extend([before[0], before[1]])

    params.append(max(1, min(limit, 50)))
    cur = await conn.execute(
        f"""{_BASE}
            where {' and '.join(where)}
            order by t.txn_date desc, t.id desc
            limit %s""",
        params,
    )
    return [_row(row) for row in await cur.fetchall()]


async def update_transaction(
    conn, user_id: uuid.UUID, txn_id: int, changes: dict, source: str = "card_action"
) -> dict | None:
    before = await get_transaction(conn, user_id, txn_id)
    if before is None:
        return None

    allowed = {
        "amount_minor",
        "txn_date",
        "payee",
        "note",
        "category_id",
        "account_id",
        "transfer_account_id",
    }
    sets = [f"{key} = %s" for key in changes if key in allowed]
    values = [changes[key] for key in changes if key in allowed]
    if not sets:
        return before

    sets.append("updated_at = now()")
    cur = await conn.execute(
        f"""update transactions set {', '.join(sets)}
             where user_id = %s and id = %s and deleted_at is null
             returning id""",
        [*values, str(user_id), txn_id],
    )
    if await cur.fetchone() is None:
        return None
    after = await get_transaction(conn, user_id, txn_id)
    await audit(conn, user_id, "transaction", txn_id, "update", before, after, source)
    return after


async def soft_delete(
    conn, user_id: uuid.UUID, txn_id: int, source: str = "card_action"
) -> dict | None:
    before = await get_transaction(conn, user_id, txn_id)
    if before is None:
        return None
    cur = await conn.execute(
        """update transactions set deleted_at = now(), updated_at = now()
             where user_id = %s and id = %s and deleted_at is null
             returning id""",
        (str(user_id), txn_id),
    )
    if await cur.fetchone() is None:
        return None
    await audit(conn, user_id, "transaction", txn_id, "delete", before, None, source)
    return before


async def restore(
    conn, user_id: uuid.UUID, txn_id: int, source: str = "card_action"
) -> dict | None:
    cur = await conn.execute(
        """update transactions set deleted_at = null, updated_at = now()
             where user_id = %s and id = %s and deleted_at is not null
             returning id""",
        (str(user_id), txn_id),
    )
    if await cur.fetchone() is None:
        return None
    after = await get_transaction(conn, user_id, txn_id)
    await audit(conn, user_id, "transaction", txn_id, "restore", None, after, source)
    return after
