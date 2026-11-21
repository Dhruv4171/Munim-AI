from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ..agent import cards as card_catalog
from ..agent.context import load_snapshot
from ..agent.loop import Ctx, Plan, decide, execute
from ..agent.tools import ToolError, ToolResult, apply_pending, run_read, validate_args
from ..config import settings
from ..db import user_tx
from ..domain import chat as chat_domain
from ..domain import pending as pending_domain
from ..domain import usage
from ..domain.models import load_profile
from .deps import bad_request, conflict, current_user_id, not_found
from .sse import stream_result

logger = logging.getLogger("munim.chat")

router = APIRouter(tags=["chat"])


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class ActionIn(BaseModel):
    action: str
    pending_action_id: int | None = None
    overrides: dict | None = None
    text: str | None = Field(default=None, max_length=2000)
    tool: str | None = None
    arguments: dict | None = None


async def _run_text(conn, user_id, content: str) -> tuple[ToolResult, Plan, int]:
    profile = await load_profile(conn, user_id)
    snapshot = await load_snapshot(conn, user_id)
    await chat_domain.add_message(conn, user_id, role="user", content=content)

    today = profile.today()
    used = await usage.requests_today(conn, user_id, today)
    allow_llm = used < settings.daily_llm_requests

    plan = await decide(content, snapshot, allow_llm=allow_llm)
    if plan.source == "llm":
        await usage.record(conn, user_id, day=today, model=settings.llm_model)

    if plan.tool is None and plan.reply is None and not allow_llm:
        result = ToolResult(
            [card_catalog.quick_replies(["Show dashboard", "My goals"])],
            "I've reached today's AI limit, so I can only use simple commands right now. "
            "Try “spent 200 on tea” or “show dashboard”.",
        )
    else:
        result = await execute(Ctx(conn, profile, user_id), plan)

    message_id = await chat_domain.add_message(
        conn,
        user_id,
        role="assistant",
        content=result.summary,
        cards=result.cards,
        tool_name=result.tool,
        unhandled=plan.tool is None and plan.reply is None,
    )
    return result, plan, message_id


@router.post("/chat/messages")
async def send_message(body: MessageIn, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        result, plan, message_id = await _run_text(
            conn, user_id, body.content.strip()
        )
    return stream_result(
        result, tool=plan.tool, message_id=message_id
    )


@router.get("/chat/messages")
async def get_history(
    request: Request,
    before: int | None = None,
    limit: int = 50,
):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        rows = await chat_domain.history(conn, user_id, before=before, limit=limit)
    return {"items": rows}


async def _confirm(
    conn, user_id, pending_id: int, overrides: dict | None
) -> tuple[ToolResult, int]:
    claimed = await pending_domain.claim(conn, user_id, pending_id)
    if claimed is None:
        raise conflict("This proposal was already handled or has expired.")

    args = dict(claimed["args"])
    if overrides:
        for key, value in overrides.items():
            if key in args or key in ("category", "account", "amount_minor", "on", "changes"):
                args[key] = value

    profile = await load_profile(conn, user_id)
    result = await apply_pending(
        Ctx(conn, profile, user_id), claimed["action"], args
    )
    message_id = await chat_domain.add_message(
        conn,
        user_id,
        role="assistant",
        content=result.summary,
        cards=result.cards,
        tool_name=result.tool,
    )
    return result, message_id


@router.post("/pending-actions/{pending_id}/confirm")
async def confirm_pending(
    pending_id: int, request: Request, body: dict | None = None
):
    user_id = await current_user_id(request)
    overrides = None
    if body:
        candidate = body.get("overrides")
        if isinstance(candidate, dict):
            overrides = candidate
    async with user_tx(user_id) as conn:
        try:
            result, message_id = await _confirm(
                conn, user_id, pending_id, overrides
            )
        except ToolError as exc:
            raise bad_request(str(exc)) from exc
    return stream_result(result, tool=result.tool, message_id=message_id)


@router.post("/pending-actions/{pending_id}/reject")
async def reject_pending(pending_id: int, request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        ok = await pending_domain.reject(conn, user_id, pending_id)
        if not ok:
            raise conflict("This proposal was already handled.")
        message_id = await chat_domain.add_message(
            conn,
            user_id,
            role="assistant",
            content="Okay, I discarded that draft. Nothing was saved.",
        )
    return {"ok": True, "message_id": message_id}


@router.post("/chat/actions")
async def chat_action(body: ActionIn, request: Request):
    user_id = await current_user_id(request)

    if body.action == "confirm":
        if body.pending_action_id is None:
            raise bad_request("confirm needs pending_action_id.")
        async with user_tx(user_id) as conn:
            try:
                result, message_id = await _confirm(
                    conn, user_id, body.pending_action_id, body.overrides
                )
            except ToolError as exc:
                raise bad_request(str(exc)) from exc
        return stream_result(result, tool=result.tool, message_id=message_id)

    if body.action == "reject":
        if body.pending_action_id is None:
            raise bad_request("reject needs pending_action_id.")
        return await reject_pending(body.pending_action_id, request)

    if body.action == "quick_reply":
        text = (body.text or "").strip()
        if not text:
            raise bad_request("quick_reply needs text.")
        async with user_tx(user_id) as conn:
            result, plan, message_id = await _run_text(conn, user_id, text)
        return stream_result(result, tool=plan.tool, message_id=message_id)

    if body.action == "refresh_card":
        if not body.tool:
            raise bad_request("refresh_card needs a tool.")
        async with user_tx(user_id) as conn:
            profile = await load_profile(conn, user_id)
            try:
                args = validate_args(body.tool, body.arguments or {})
                result = await run_read(Ctx(conn, profile, user_id), body.tool, args)
            except ToolError as exc:
                raise bad_request(str(exc)) from exc
            message_id = await chat_domain.add_message(
                conn,
                user_id,
                role="assistant",
                content=result.summary,
                cards=result.cards,
                tool_name=result.tool,
            )
        return stream_result(result, tool=result.tool, message_id=message_id)

    raise bad_request(f"Unknown action {body.action!r}.")
