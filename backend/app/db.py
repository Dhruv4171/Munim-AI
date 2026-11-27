from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from .config import settings

_pool: AsyncConnectionPool | None = None


async def open_pool() -> None:
    global _pool
    _pool = AsyncConnectionPool(
        settings.database_url,
        min_size=settings.db_pool_min,
        max_size=settings.db_pool_max,
        kwargs={"row_factory": dict_row},
        open=False,
    )
    await _pool.open()


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def pool() -> AsyncConnectionPool:
    if _pool is None:
        raise RuntimeError("database pool is not open")
    return _pool


@asynccontextmanager
async def user_tx(user_id: uuid.UUID) -> AsyncIterator:
    """Every query runs inside a transaction with app.user_id set.

    RLS reads current_setting('app.user_id'); set_config(..., true) is
    transaction-local, so a pooled connection cannot leak one user's context
    into the next request.
    """
    async with pool().connection() as conn:
        async with conn.transaction():
            await conn.execute(
                "select set_config('app.user_id', %s, true)", (str(user_id),)
            )
            yield conn


async def resolve_identity(
    issuer: str, subject: str, email: str, name: str | None
) -> uuid.UUID:
    """Map an external (issuer, subject) to an internal user id.

    The resolver is SECURITY DEFINER and owned by munim_auth; the app role
    cannot read auth_identities or look across users itself.
    """
    async with pool().connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "select resolve_user(%s, %s, %s, %s) as id",
                (issuer, subject, email, name or email.split("@")[0]),
            )
            row = await cur.fetchone()
            assert row is not None
            return row["id"]


async def check_user_exists(email: str) -> bool:
    async with pool().connection() as conn:
        cur = await conn.execute("select user_exists(%s) as exists", (email.strip().lower(),))
        row = await cur.fetchone()
        return bool(row and row["exists"])


async def get_dev_users() -> list[dict[str, str]]:
    async with pool().connection() as conn:
        cur = await conn.execute("select email, display_name from list_dev_users()")
        rows = await cur.fetchall()
        return [{"email": r["email"], "name": r["display_name"] or r["email"].split("@")[0]} for r in rows]

