from __future__ import annotations

import json

from fastapi.responses import StreamingResponse

from ..agent.tools import ToolResult


def profile_json(profile) -> dict:
    return {
        "id": str(profile.id),
        "email": profile.email,
        "display_name": profile.display_name,
        "currency": profile.currency,
        "timezone": profile.timezone,
        "week_starts_on": profile.week_starts_on,
        "month_start_day": profile.month_start_day,
        "monthly_income_minor": profile.monthly_income_minor,
        "spending_budget_minor": getattr(profile, "spending_budget_minor", None),
        "onboarding_step": profile.onboarding_step,
        "points_total": profile.points_total,
    }


def event(event_id: int, name: str, data: dict) -> str:
    return (
        f"id: {event_id}\n"
        f"event: {name}\n"
        f"data: {json.dumps(data, default=str, ensure_ascii=False)}\n\n"
    )


def stream_result(
    result: ToolResult, *, tool: str | None = None, message_id: int | None = None
) -> StreamingResponse:
    async def generate():
        counter = 1
        if tool:
            yield event(counter, "tool_call", {"name": tool})
            counter += 1
        for card in result.cards:
            yield event(counter, "card", card)
            counter += 1
        yield event(counter, "token", {"text": result.summary})
        counter += 1
        yield event(counter, "done", {"message_id": message_id})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
        },
    )
