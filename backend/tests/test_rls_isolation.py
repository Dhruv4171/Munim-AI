from __future__ import annotations

import uuid

import psycopg
import pytest
from psycopg.rows import dict_row

from app.config import settings


@pytest.fixture
def db_conn():
    with psycopg.connect(settings.database_url, autocommit=True, row_factory=dict_row) as conn:
        yield conn


def test_resolve_user_idempotency_and_linking(db_conn):
    # 1. Resolving the same issuer/subject returns the same UUID
    email_a = f"test_a_{uuid.uuid4().hex[:8]}@example.com"
    with db_conn.cursor() as cur:
        cur.execute("SELECT resolve_user(%s, %s, %s, %s) as uid", ("google", "sub_1", email_a, "User A"))
        uid_1 = cur.fetchone()["uid"]

        cur.execute("SELECT resolve_user(%s, %s, %s, %s) as uid", ("google", "sub_1", email_a, "User A"))
        uid_2 = cur.fetchone()["uid"]
        assert uid_1 == uid_2

        # 2. Same verified email from email provider links to the exact same profile
        cur.execute("SELECT resolve_user(%s, %s, %s, %s) as uid", ("email_provider", "sub_email_1", email_a, "User A"))
        uid_linked = cur.fetchone()["uid"]
        assert uid_linked == uid_1


def test_rls_user_isolation(db_conn):
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    email_a = f"isolation_a_{uuid.uuid4().hex[:8]}@example.com"
    email_b = f"isolation_b_{uuid.uuid4().hex[:8]}@example.com"

    # Create profiles using resolve_user
    with db_conn.cursor() as cur:
        cur.execute("SELECT resolve_user('test', %s, %s, 'A') as uid", (str(user_a), email_a))
        uid_a = cur.fetchone()["uid"]
        cur.execute("SELECT resolve_user('test', %s, %s, 'B') as uid", (str(user_b), email_b))
        uid_b = cur.fetchone()["uid"]

    # Session A: insert account and transaction
    with psycopg.connect(settings.database_url, row_factory=dict_row) as conn_a:
        with conn_a.transaction():
            with conn_a.cursor() as cur_a:
                cur_a.execute("SELECT set_config('app.user_id', %s, true)", (str(uid_a),))
                cur_a.execute(
                    "INSERT INTO accounts (user_id, name, type, opening_minor) VALUES (%s, 'Cash A', 'cash', 10000) RETURNING id",
                    (str(uid_a),),
                )
                acc_a_id = cur_a.fetchone()["id"]
                cur_a.execute(
                    "INSERT INTO categories (user_id, name, kind) VALUES (%s, 'Food A', 'expense') RETURNING id",
                    (str(uid_a),),
                )
                cat_a_id = cur_a.fetchone()["id"]
                cur_a.execute(
                    """INSERT INTO transactions (user_id, type, amount_minor, txn_date, account_id, category_id, payee)
                       VALUES (%s, 'expense', 2500, CURRENT_DATE, %s, %s, 'Store A') RETURNING id""",
                    (str(uid_a), acc_a_id, cat_a_id),
                )
                txn_a_id = cur_a.fetchone()["id"]

    # Session B: verify User B cannot read or modify User A's data
    with psycopg.connect(settings.database_url, row_factory=dict_row) as conn_b:
        with conn_b.transaction():
            with conn_b.cursor() as cur_b:
                cur_b.execute("SELECT set_config('app.user_id', %s, true)", (str(uid_b),))

                # User B reading accounts sees 0 of User A's accounts
                cur_b.execute("SELECT * FROM accounts WHERE id = %s", (acc_a_id,))
                assert cur_b.fetchone() is None

                # User B reading transactions sees 0 of User A's transactions
                cur_b.execute("SELECT * FROM transactions WHERE id = %s", (txn_a_id,))
                assert cur_b.fetchone() is None

                # User B attempting to update User A's transaction affects 0 rows
                cur_b.execute("UPDATE transactions SET amount_minor = 99999 WHERE id = %s", (txn_a_id,))
                assert cur_b.rowcount == 0

                # User B attempting to delete User A's transaction affects 0 rows
                cur_b.execute("DELETE FROM transactions WHERE id = %s", (txn_a_id,))
                assert cur_b.rowcount == 0

                # User B reading account_balances view sees no row for User A's account
                cur_b.execute("SELECT * FROM account_balances WHERE account_id = %s", (acc_a_id,))
                assert cur_b.fetchone() is None


def test_auth_identities_table_forbidden_for_app_role(db_conn):
    # munim_app must have NO direct access to auth_identities (only via resolve_user)
    with db_conn.cursor() as cur:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute("SELECT * FROM auth_identities")

