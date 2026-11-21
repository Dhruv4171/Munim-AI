from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ..db import user_tx
from .deps import bad_request, current_user_id, not_found

router = APIRouter(prefix="/categories", tags=["categories"])


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    kind: str = Field(pattern="^(expense|income)$")
    parent_id: int | None = None


class CategoryPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    is_archived: bool | None = None


@router.get("")
async def list_categories(request: Request, kind: str | None = None):
    user_id = await current_user_id(request)
    where = ["user_id = %s"]
    params: list = [str(user_id)]
    if kind in ("expense", "income"):
        where.append("kind = %s")
        params.append(kind)
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            f"""select id, name, kind, parent_id, is_archived
                  from categories where {' and '.join(where)}
                 order by kind, name""",
            params,
        )
        rows = [dict(row) for row in await cur.fetchall()]
    return {"items": rows}


@router.post("")
async def create_category(body: CategoryIn, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            """insert into categories (user_id, name, kind, parent_id)
               values (%s, %s, %s, %s)
               on conflict do nothing
               returning id, name, kind, parent_id, is_archived""",
            (str(user_id), body.name.strip(), body.kind, body.parent_id),
        )
        row = await cur.fetchone()
        if row is None:
            raise bad_request("That category already exists.", "conflict")
    return dict(row)


@router.patch("/{category_id}")
async def patch_category(category_id: int, body: CategoryPatch, request: Request):
    user_id = await current_user_id(request)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise bad_request("Nothing to change.")
    allowed = {"name", "is_archived"}
    sets = [f"{key} = %s" for key in changes if key in allowed]
    values = [changes[key] for key in changes if key in allowed]
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            f"""update categories set {', '.join(sets)}
                 where user_id = %s and id = %s
                 returning id, name, kind, parent_id, is_archived""",
            [*values, str(user_id), category_id],
        )
        row = await cur.fetchone()
    if row is None:
        raise not_found("Category not found.")
    return dict(row)


@router.delete("/{category_id}")
async def archive_category(category_id: int, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        cur = await conn.execute(
            """update categories set is_archived = true
                where user_id = %s and id = %s and is_archived = false
                returning id""",
            (str(user_id), category_id),
        )
        if await cur.fetchone() is None:
            raise not_found("Category not found or already archived.")
    return {"ok": True}
