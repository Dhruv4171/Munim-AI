from __future__ import annotations

import asyncio
import sys

import psycopg
import pytest

from app.config import settings

if sys.platform == "win32":
    # psycopg cannot run async on Windows' default ProactorEventLoop, so the
    # app's connection pool never connects there and every DB test would spin
    # until PoolTimeout. The selector loop is what Linux uses anyway.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

_db_checked = False
_db_available = False
_db_reason = ""


async def _async_probe(url: str) -> None:
    """Mirror how the app connects, not just whether Postgres answers."""
    conn = await psycopg.AsyncConnection.connect(url, connect_timeout=3)
    await conn.close()


def _probe() -> None:
    """Decide once whether a reachable database exists for the DB-backed tests."""
    global _db_checked, _db_available, _db_reason
    if _db_checked:
        return
    _db_checked = True
    try:
        with psycopg.connect(settings.database_url, connect_timeout=3):
            pass
        # Sync reachability is not enough: the tests drive the async pool.
        asyncio.run(_async_probe(settings.database_url))
        _db_available = True
    except Exception as exc:  # any failure just means "skip, don't fail"
        _db_available = False
        _db_reason = str(exc).splitlines()[0][:160]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Skip tests that need Postgres when no reachable database is configured.

    Without this a host that cannot reach the database reports collection
    errors instead of a clean skip, which hides the real signal.
    """
    _probe()
    if _db_available:
        return
    skip = pytest.mark.skip(
        reason=f"no reachable database ({_db_reason}); run inside the backend container"
    )
    for item in items:
        needs_db = item.get_closest_marker("db") or any(
            name in str(item.fspath) for name in ("test_rls_isolation", "test_api")
        )
        if needs_db:
            item.add_marker(skip)
