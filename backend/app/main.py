from __future__ import annotations

import asyncio
import logging
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

try:
    from slowapi import _rate_limit_exceeded_handler
    from slowapi.errors import RateLimitExceeded
    _has_slowapi = True
except ImportError:
    _has_slowapi = False

from .agent.llm import warm as warm_llm
from .api import accounts, auth, budgets, categories, chat, goals, insights, me, rewards
from .api import transactions as transactions_api
from .config import settings
from .db import close_pool, open_pool
from .limiter import limiter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("munim")

UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    await open_pool()
    # Load the local model in the background so the first chat of a restart
    # does not wait on (or time out during) a cold model load.
    warm_task = asyncio.create_task(warm_llm())
    logger.info("munim api ready (env=%s, llm=%s)", settings.env, settings.llm_provider)
    try:
        yield
    finally:
        warm_task.cancel()
        await close_pool()


app = FastAPI(
    title="Munim API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.env == "dev" else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.env == "dev" else None,
)

app.state.limiter = limiter
if _has_slowapi:
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$" if settings.env == "dev" else None,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    max_age=600,
)


def is_origin_allowed(origin: str | None) -> bool:
    if not origin:
        return False
    norm = origin.rstrip("/")
    allowed = {o.rstrip("/") for o in settings.origins}
    if norm in allowed:
        return True
    if settings.env == "dev":
        # In dev mode, allow any local host origin on any port (5173, 5174, 3000, etc.)
        if re.match(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$", norm, re.I):
            return True
    return False


@app.middleware("http")
async def origin_check(request: Request, call_next):
    """Cookie-authenticated writes must come from an allowed origin.

    Bearer-token clients (tests, mobile) send no cookie, so CSRF does not
    apply to them. Browsers always attach Origin to unsafe cross-origin
    requests, which is exactly what this rejects.
    """
    if (
        request.method in UNSAFE
        and settings.cookie_name in request.cookies
    ):
        origin = request.headers.get("origin")
        if origin is None:
            if settings.env != "dev":
                return JSONResponse(
                    status_code=403,
                    content={
                        "error": {
                            "code": "forbidden",
                            "message": "Missing Origin on a cookie-authenticated write.",
                        }
                    },
                )
        elif not is_origin_allowed(origin):
            logger.warning("Rejected origin: %r (allowed: %r, env=%s)", origin, settings.origins, settings.env)
            return JSONResponse(
                status_code=403,
                content={
                    "error": {
                        "code": "forbidden",
                        "message": "Origin is not allowed.",
                    }
                },
            )
    return await call_next(request)


def _error(status: int, code: str, message: str, fields=None) -> JSONResponse:
    payload = {"code": code, "message": message}
    if fields:
        payload["fields"] = fields
    return JSONResponse(status_code=status, content={"error": payload})


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    detail = exc.detail
    if isinstance(detail, dict) and "error" in detail:
        return JSONResponse(status_code=exc.status_code, content=detail)
    code = {
        400: "validation_error",
        401: "unauthorized",
        403: "forbidden",
        404: "not_found",
        409: "conflict",
        429: "rate_limited",
    }.get(exc.status_code, "error")
    return _error(exc.status_code, code, str(detail))


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    fields = {}
    for error in exc.errors():
        key = ".".join(str(part) for part in error.get("loc", ()) if part != "body")
        fields[key or "body"] = error.get("msg", "invalid")
    return _error(400, "validation_error", "Some fields need fixing.", fields)


@app.exception_handler(LookupError)
async def lookup_error_handler(request: Request, exc: LookupError):
    # Stale/deleted user session cookie auto-cleared
    resp = _error(401, "unauthorized", str(exc) or "User profile not found. Please sign in.")
    resp.delete_cookie(settings.cookie_name, path="/")
    return resp


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    logger.exception("unhandled error on %s %s", request.method, request.url.path)
    return _error(500, "error", "Something went wrong on our side.")


@app.get("/health")
@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "env": settings.env}


@app.get("/api/v1/health/llm")
async def health_llm():
    from .agent.llm import NullClient, get_llm
    client = get_llm()
    if isinstance(client, NullClient):
        return {"status": "disabled", "provider": "none"}
    return {
        "status": "configured",
        "provider": client.name,
        "model": getattr(client, "model", None),
    }


for router in (
    auth.router,
    me.router,
    chat.router,
    insights.router,
    transactions_api.router,
    accounts.router,
    categories.router,
    budgets.router,
    goals.router,
    rewards.router,
):
    app.include_router(router, prefix="/api/v1")
