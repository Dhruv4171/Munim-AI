from __future__ import annotations

import re

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from ..config import settings
from ..db import resolve_identity, user_tx
from ..domain.categories import ensure_seed
from ..domain.models import load_profile
from ..security import (
    AuthError,
    create_session_token,
    verify_provider_token,
)
from .deps import current_user_id, unauthorized
from .sse import profile_json

router = APIRouter(prefix="/auth", tags=["auth"])

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class DevLogin(BaseModel):
    email: str
    name: str | None = None


class ProviderSession(BaseModel):
    access_token: str


def _set_session(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


async def _session_for(
    response: Response, issuer: str, subject: str, email: str, name: str | None
) -> dict:
    user_id = await resolve_identity(issuer, subject, email, name)
    async with user_tx(user_id) as conn:
        await ensure_seed(conn, user_id)
        profile = await load_profile(conn, user_id)
    _set_session(response, create_session_token(user_id))
    return profile_json(profile)


@router.post("/dev-login")
async def dev_login(body: DevLogin, response: Response):
    """Local development only. Never enabled outside MUNIM_ENV=dev."""
    if settings.env != "dev":
        raise unauthorized("Dev login is disabled.")
    email = body.email.strip().lower()
    if not _EMAIL.match(email):
        raise unauthorized("Enter a valid email.")
    return await _session_for(response, "dev", email, email, body.name)


@router.post("/session")
async def create_session(body: ProviderSession, response: Response):
    try:
        claims = verify_provider_token(body.access_token)
    except AuthError as exc:
        raise unauthorized(str(exc)) from exc

    email = claims.get("email")
    if not email or claims.get("email_verified") is not True:
        raise unauthorized("A verified email is required.")
    subject = claims.get("sub")
    if not subject:
        raise unauthorized("The token has no subject.")

    return await _session_for(
        response,
        str(claims.get("iss") or "provider"),
        str(subject),
        str(email).lower(),
        claims.get("name"),
    )


@router.delete("/session")
async def delete_session(response: Response):
    response.delete_cookie(settings.cookie_name, path="/")
    return {"ok": True}


@router.get("/session")
async def read_session(request: Request):
    user_id = await current_user_id(request)
    async with user_tx(user_id) as conn:
        profile = await load_profile(conn, user_id)
    return profile_json(profile)
