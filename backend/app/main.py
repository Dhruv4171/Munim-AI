from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .api import accounts, auth, budgets, categories, chat, goals, insights, me, rewards
from .api import transactions as transactions_api
from .config import settings
from .db import close_pool, open_pool

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("munim")

UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    await open_pool()
    logger.info("munim api ready (env=%s, llm=%s)", settings.env, settings.llm_provider)
    try:
        yield
    finally:
        await close_pool()


app = FastAPI(
    title="Munim API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.env == "dev" else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.env == "dev" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key"],
    max_age=600,
)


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
        elif origin not in settings.origins:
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


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    logger.exception("unhandled error on %s %s", request.method, request.url.path)
    return _error(500, "error", "Something went wrong on our side.")


@app.get("/health")
@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "env": settings.env}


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
