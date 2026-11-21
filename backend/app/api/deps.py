from __future__ import annotations

import uuid

from fastapi import HTTPException, Request

from ..config import settings
from ..security import AuthError, decode_session_token


def unauthorized(message: str = "Sign in first.") -> HTTPException:
    return HTTPException(401, {"error": {"code": "unauthorized", "message": message}})


def bad_request(message: str, code: str = "validation_error") -> HTTPException:
    return HTTPException(400, {"error": {"code": code, "message": message}})


def not_found(message: str = "Not found.") -> HTTPException:
    return HTTPException(404, {"error": {"code": "not_found", "message": message}})


def conflict(message: str) -> HTTPException:
    return HTTPException(409, {"error": {"code": "conflict", "message": message}})


async def current_user_id(request: Request) -> uuid.UUID:
    token = request.cookies.get(settings.cookie_name)
    if not token:
        header = request.headers.get("authorization", "")
        if header.lower().startswith("bearer "):
            token = header.split(" ", 1)[1].strip()
    if not token:
        raise unauthorized()
    try:
        return decode_session_token(token)
    except AuthError as exc:
        raise unauthorized("Your session expired. Sign in again.") from exc
