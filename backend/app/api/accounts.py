from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ..db import user_tx
from .deps import bad_request, current_user_id, not_found

router = APIRouter(prefix="/accounts", tags=["accounts"])


class AccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    type: str = Field(pattern="^(cash|bank|wallet|credit_card)$")
    opening_minor: int = 0


class AccountPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    opening_minor: int | None = None
    is_archived: bool | None = None


@router.get("")
async def list_accounts(request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            """select account_id, name, type, is_archived, balance_minor
                 from account_balances where user_id = %s order by account_id""",
            (str(user_id),),
        )
        rows = [
            {
                "id": row["account_id"],
                "name": row["name"],
                "type": row["type"],
                "is_archived": row["is_archived"],
                "balance_minor": int(row["balance_minor"]),
            }
            for row in await cur.fetchall()
        ]
    return {"items": rows, "total_minor": sum(r["balance_minor"] for r in rows)}


@router.post("")
async def create_account(body: AccountIn, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            """insert into accounts (user_id, name, type, opening_minor)
               values (%s, %s, %s, %s)
               on conflict (user_id, name) do nothing
               returning id, name, type, opening_minor, is_archived""",
            (str(user_id), body.name.strip(), body.type, body.opening_minor),
        )
        row = await cur.fetchone()
        if row is None:
            raise bad_request("An account with that name already exists.", "conflict")
    return {**dict(row), "balance_minor": row["opening_minor"]}


@router.patch("/{account_id}")
async def patch_account(account_id: int, body: AccountPatch, request: Request):
    user_id = await current_user_id(request)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise bad_request("Nothing to change.")
    allowed = {"name", "opening_minor", "is_archived"}
    sets = [f"{key} = %s" for key in changes if key in allowed]
    values = [changes[key] for key in changes if key in allowed]
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            f"""update accounts set {', '.join(sets)}
                 where user_id = %s and id = %s
                 returning id, name, type, opening_minor, is_archived""",
            [*values, str(user_id), account_id],
        )
        row = await cur.fetchone()
    if row is None:
        raise not_found("Account not found.")
    return dict(row)


@router.delete("/{account_id}")
async def archive_account(account_id: int, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            """update accounts set is_archived = true
                where user_id = %s and id = %s and is_archived = false
                returning id""",
            (str(user_id), account_id),
        )
        if await cur.fetchone() is None:
            raise not_found("Account not found or already archived.")
    return {"ok": True}
