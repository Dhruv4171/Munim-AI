from __future__ import annotations

import re

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from ..config import settings
from ..db import check_user_exists, get_dev_users, resolve_identity, user_tx
from ..domain.categories import ensure_seed
from ..domain.models import load_profile
from ..limiter import limiter
from ..security import (
    AuthError,
    create_session_token,
    verify_provider_token,
)
from .deps import bad_request, conflict, current_user_id, not_found, unauthorized
from .sse import profile_json

router = APIRouter(prefix="/auth", tags=["auth"])

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class DevLogin(BaseModel):
    email: str
    name: str | None = None


class SignUpRequest(BaseModel):
    email: str
    name: str


class LoginRequest(BaseModel):
    email: str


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


@router.post("/signup")
@limiter.limit("10/minute")
async def signup(request: Request, body: SignUpRequest, response: Response):
    email = body.email.strip().lower()
    name = body.name.strip()
    if not _EMAIL.match(email):
        raise bad_request("Enter a valid email address.")
    if not name or len(name) < 2:
        raise bad_request("Display name must be at least 2 characters.")

    if await check_user_exists(email):
        raise conflict("An account with this email already exists. Please sign in instead.")

    return await _session_for(response, "dev", email, email, name)


@router.post("/login")
@limiter.limit("10/minute")
async def login(request: Request, body: LoginRequest, response: Response):
    email = body.email.strip().lower()
    if not _EMAIL.match(email):
        raise bad_request("Enter a valid email address.")

    if not await check_user_exists(email):
        raise unauthorized("Invalid credentials.")

    return await _session_for(response, "dev", email, email, None)


@router.get("/dev-users")
async def list_available_users():
    if settings.env != "dev":
        return []
    return await get_dev_users()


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
async def read_session(request: Request, response: Response):
    user_id = await current_user_id(request)
    try:
        async with user_tx(user_id) as conn:
            profile = await load_profile(conn, user_id)
        return profile_json(profile)
    except LookupError:
        err_resp = JSONResponse(
            status_code=401,
            content={"error": {"code": "unauthorized", "message": "Session invalid or user profile not found."}},
        )
        err_resp.delete_cookie(settings.cookie_name, path="/")
        return err_resp
