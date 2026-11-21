#!/usr/bin/env python
"""Create the Munim database, apply migrations, and set role passwords.

Usage (PowerShell):
  $env:MUNIM_ADMIN_DATABASE_URL="postgresql://postgres:PASSWORD@localhost:5432/postgres"
  python backend/scripts/bootstrap.py

The admin URL must be a superuser (or a role with CREATEDB + CREATEROLE).
The API then connects with MUNIM_DATABASE_URL as munim_app, which has no
BYPASSRLS.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "migrations"


import time

def split_dbname(url: str) -> tuple[str, str]:
    parts = conninfo_to_dict(url)
    dbname = parts.get("dbname") or "postgres"
    parts["dbname"] = "postgres"
    return dbname, make_conninfo(**parts)


def wait_for_postgres(base_url: str, max_retries: int = 30) -> None:
    for attempt in range(1, max_retries + 1):
        try:
            with psycopg.connect(base_url, autocommit=True, connect_timeout=3) as conn:
                conn.execute("select 1")
                return
        except psycopg.OperationalError as exc:
            if attempt == max_retries:
                raise
            print(f"Waiting for postgres (attempt {attempt}/{max_retries})...")
            time.sleep(1)


def ensure_database(admin_url: str, dbname: str) -> None:
    _, base_url = split_dbname(admin_url)
    wait_for_postgres(base_url)
    with psycopg.connect(base_url, autocommit=True) as conn:
        exists = conn.execute(
            "select 1 from pg_database where datname = %s", (dbname,)
        ).fetchone()
        if not exists:
            conn.execute(sql.SQL("create database {}").format(sql.Identifier(dbname)))
            print(f"created database {dbname}")


def apply_migrations(db_url: str) -> None:
    with psycopg.connect(db_url) as conn:
        conn.execute(
            """create table if not exists schema_migrations (
                   version text primary key,
                   applied_at timestamptz not null default now()
               )"""
        )
        conn.commit()
        for path in sorted(MIGRATIONS.glob("*.sql")):
            version = path.stem
            done = conn.execute(
                "select 1 from schema_migrations where version = %s", (version,)
            ).fetchone()
            if done:
                print(f"skip {version}")
                continue
            print(f"apply {version}")
            conn.execute(path.read_text(encoding="utf-8"))
            conn.execute(
                "insert into schema_migrations (version) values (%s)", (version,)
            )
            conn.commit()
            print(f"applied {version}")


def set_passwords(db_url: str, app_password: str) -> None:
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute(
            sql.SQL("alter role munim_app with login password {}").format(
                sql.Literal(app_password)
            )
        )
    print("set munim_app password")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--admin-url",
        default=os.environ.get("MUNIM_ADMIN_DATABASE_URL"),
        help="superuser connection string (default: MUNIM_ADMIN_DATABASE_URL)",
    )
    parser.add_argument(
        "--app-url",
        default=os.environ.get(
            "MUNIM_DATABASE_URL",
            "postgresql://munim_app:munim_dev_password@localhost:5432/munim",
        ),
        help="application connection string (default: MUNIM_DATABASE_URL)",
    )
    parser.add_argument(
        "--app-password",
        default=os.environ.get("MUNIM_APP_PASSWORD", "munim_dev_password"),
    )
    parser.add_argument("--db-name", default=None)
    args = parser.parse_args()

    if not args.admin_url:
        print(
            "Set MUNIM_ADMIN_DATABASE_URL or pass --admin-url, for example:\n"
            "  postgresql://postgres:PASSWORD@localhost:5432/postgres",
            file=sys.stderr,
        )
        return 2

    app_parts = conninfo_to_dict(args.app_url)
    dbname = args.db_name or app_parts.get("dbname") or "munim"

    ensure_database(args.admin_url, dbname)

    admin_db_url = make_conninfo(**{**conninfo_to_dict(args.admin_url), "dbname": dbname})
    apply_migrations(admin_db_url)
    set_passwords(admin_db_url, args.app_password)

    print("\nready")
    print(f"  app url: {args.app_url}")
    print(f"  db:      {dbname}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
