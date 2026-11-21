from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt

from .config import settings


class AuthError(Exception):
    pass


def create_session_token(user_id: uuid.UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "iss": "munim",
        "aud": "munim-web",
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(hours=settings.session_ttl_hours),
    }
    return jwt.encode(payload, settings.session_secret, algorithm="HS256")


def decode_session_token(token: str) -> uuid.UUID:
    try:
        payload = jwt.decode(
            token,
            settings.session_secret,
            algorithms=["HS256"],
            audience="munim-web",
            issuer="munim",
        )
    except jwt.PyJWTError as exc:
        raise AuthError("invalid session") from exc
    try:
        return uuid.UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise AuthError("invalid session subject") from exc


def verify_provider_token(token: str) -> dict:
    """Verify a provider-issued JWT. Only HS256 is wired for now.

    For a real provider (Supabase/Auth0/Firebase) swap this for JWKS
    verification; the rest of the app only needs the claims.
    """
    if not settings.provider_jwt_secret:
        raise AuthError("provider token verification is not configured")
    try:
        return jwt.decode(
            token,
            settings.provider_jwt_secret,
            algorithms=["HS256"],
            audience=settings.provider_jwt_audience,
            issuer=settings.provider_jwt_issuer,
            options={
                "verify_aud": bool(settings.provider_jwt_audience),
                "verify_iss": bool(settings.provider_jwt_issuer),
            },
        )
    except jwt.PyJWTError as exc:
        raise AuthError("invalid provider token") from exc
