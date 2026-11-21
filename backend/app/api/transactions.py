from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ..db import user_tx
from ..domain import transactions as txn_domain
from ..domain.categories import resolve_account, resolve_category
from ..domain.models import load_profile
from ..domain.periods import period_bounds
from .deps import bad_request, current_user_id, not_found

router = APIRouter(prefix="/transactions", tags=["transactions"])


class TransactionIn(BaseModel):
    type: str = Field(pattern="^(expense|income|transfer)$")
    amount_minor: int = Field(gt=0)
    txn_date: date | None = None
    account: str | None = None
    account_id: int | None = None
    category: str | None = None
    category_id: int | None = None
    to_account: str | None = None
    to_account_id: int | None = None
    payee: str | None = Field(default=None, max_length=120)
    note: str | None = Field(default=None, max_length=500)


class TransactionPatch(BaseModel):
    amount_minor: int | None = Field(default=None, gt=0)
    txn_date: date | None = None
    account: str | None = None
    category: str | None = None
    payee: str | None = Field(default=None, max_length=120)
    note: str | None = Field(default=None, max_length=500)


def _decode_cursor(cursor: str | None) -> tuple[date, int] | None:
    if not cursor:
        return None
    try:
        day, ident = cursor.split("|", 1)
        return date.fromisoformat(day), int(ident)
    except ValueError as exc:
        raise bad_request("Bad cursor.") from exc


@router.get("")
async def list_transactions(
    request: Request,
    period: str = "this_month",
    from_date: date | None = None,
    to_date: date | None = None,
    type: str | None = None,
    category: str | None = None,
    payee: str | None = None,
    q: str | None = None,
    min_minor: int | None = None,
    max_minor: int | None = None,
    limit: int = 50,
    cursor: str | None = None,
):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        bounds = period_bounds(
            period,
            week_starts_on=profile.week_starts_on,
            month_start_day=profile.month_start_day,
            today=profile.today(),
            from_date=from_date,
            to_date=to_date,
        )
        marker = _decode_cursor(cursor)
        limit = max(1, min(limit, 200))
        rows = await txn_domain.list_transactions(
            conn,
            user_id,
            bounds.start,
            bounds.end,
            kind=type,
            category=category,
            payee=payee,
            query=q,
            min_minor=min_minor,
            max_minor=max_minor,
            limit=limit + 1,
            before=marker,
        )

    page = rows[:limit]
    next_cursor = None
    if len(rows) > limit and page:
        last = page[-1]
        next_cursor = f"{last['txn_date']}|{last['id']}"
    return {
        "period": {
            "key": bounds.key,
            "from": bounds.start.isoformat(),
            "to": bounds.end.isoformat(),
        },
        "items": page,
        "next_cursor": next_cursor,
    }


@router.post("")
async def create_transaction(body: TransactionIn, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
        when = body.txn_date or profile.today()

        if body.account_id:
            account_id = body.account_id
        else:
            account_id = (await resolve_account(conn, user_id, body.account))[0]

        transfer_id = None
        category_id = None
        if body.type == "transfer":
            if body.to_account_id:
                transfer_id = body.to_account_id
            elif body.to_account:
                transfer_id = (await resolve_account(conn, user_id, body.to_account))[0]
            else:
                raise bad_request("A transfer needs a destination account.")
            if transfer_id == account_id:
                raise bad_request("Source and destination must differ.")
        else:
            if body.category_id:
                category_id = body.category_id
            else:
                category_id = (
                    await resolve_category(conn, user_id, body.type, body.category)
                )[0]

        txn = await txn_domain.insert_transaction(
            conn,
            user_id,
            kind=body.type,
            amount_minor=body.amount_minor,
            txn_date=when,
            account_id=account_id,
            category_id=category_id,
            transfer_account_id=transfer_id,
            payee=body.payee,
            note=body.note,
            source="card_action",
        )
    return txn


@router.get("/{txn_id}")
async def get_transaction(txn_id: int, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        txn = await txn_domain.get_transaction(conn, user_id, txn_id)
    if txn is None:
        raise not_found("Transaction not found.")
    return txn


@router.patch("/{txn_id}")
async def patch_transaction(txn_id: int, body: TransactionPatch, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        txn = await txn_domain.get_transaction(conn, user_id, txn_id)
        if txn is None:
            raise not_found("Transaction not found.")

        changes: dict = {}
        if body.amount_minor is not None:
            changes["amount_minor"] = body.amount_minor
        if body.txn_date is not None:
            changes["txn_date"] = body.txn_date
        if body.payee is not None:
            changes["payee"] = body.payee
        if body.note is not None:
            changes["note"] = body.note
        if body.account:
            changes["account_id"] = (
                await resolve_account(conn, user_id, body.account)
            )[0]
        if body.category:
            changes["category_id"] = (
                await resolve_category(conn, user_id, txn["type"], body.category)
            )[0]

        updated = await txn_domain.update_transaction(conn, user_id, txn_id, changes)
    if updated is None:
        raise not_found("Transaction not found.")
    return updated


@router.delete("/{txn_id}")
async def delete_transaction(txn_id: int, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        txn = await txn_domain.soft_delete(conn, user_id, txn_id)
    if txn is None:
        raise not_found("Transaction not found.")
    return {"ok": True, "transaction": txn}


@router.post("/{txn_id}/restore")
async def restore_transaction(txn_id: int, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        txn = await txn_domain.restore(conn, user_id, txn_id)
    if txn is None:
        raise not_found("Transaction not found or not deleted.")
    return txn


@router.post("/undo")
async def undo_last(request: Request):
    """Revert the user's most recent audited transaction change."""
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            """select id, entity_id, action, before, after
                 from audit_log
                where user_id = %s and entity = 'transaction'
                order by at desc, id desc limit 1""",
            (str(user_id),),
        )
        entry = await cur.fetchone()
        if entry is None:
            raise not_found("Nothing to undo.")

        txn_id = int(entry["entity_id"])
        if entry["action"] == "create":
            txn = await txn_domain.soft_delete(conn, user_id, txn_id, source="card_action")
            message = "Removed the last transaction."
        elif entry["action"] == "delete":
            txn = await txn_domain.restore(conn, user_id, txn_id, source="card_action")
            message = "Restored the transaction."
        elif entry["action"] == "update" and entry["before"]:
            before = entry["before"]
            changes = {
                key: before[key]
                for key in ("amount_minor", "payee", "note")
                if key in before
            }
            if "txn_date" in before:
                changes["txn_date"] = date.fromisoformat(before["txn_date"])
            txn = await txn_domain.update_transaction(
                conn, user_id, txn_id, changes, source="card_action"
            )
            message = "Reverted the last edit."
        else:
            txn = await txn_domain.soft_delete(conn, user_id, txn_id, source="card_action")
            message = "Reverted the last change."

    return {"ok": True, "message": message, "transaction": txn}
