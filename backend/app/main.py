"""NyayaSetu AI FastAPI application factory."""

import hashlib
import re
import time
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .api.routes import analysis, chat, documents, system, whatsapp
from .core.config import ROOT, Settings
from .core.logging import configure_logging, log_event
from .documents import MAX
from .provider import provider
from .services.ratelimit import build_rate_limiter
from .services.storage import Base, Record, build_storage

__all__ = ["Base", "Owner", "Record", "Settings", "create_app", "identity"]


def identity(authorization: str = Header(default="")) -> str:
    if not re.fullmatch(r"Bearer [a-f0-9]{64}", authorization):
        raise HTTPException(401, "Session required.")
    return hashlib.sha256(authorization.encode()).hexdigest()


Owner = Annotated[str, Depends(identity)]


def _client_ip(request: Request, cfg: Settings) -> str:
    if cfg.hosted or cfg.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",", 1)[0].strip() or "local"
    return request.client.host if request.client else "local"


def create_app(cfg: Settings | None = None) -> FastAPI:
    cfg = cfg or Settings()
    configure_logging(cfg.log_level)
    storage = build_storage(cfg)
    limiter = build_rate_limiter(cfg)
    upload_limit = 4_000_000 if cfg.hosted else MAX

    disable_docs = cfg.hosted and cfg.app_env == "production"
    app = FastAPI(
        title=cfg.app_name,
        docs_url=None if disable_docs else "/docs",
        redoc_url=None if disable_docs else "/redoc",
        openapi_url=None if disable_docs else "/openapi.json",
    )
    prefix = "/api/v1"

    def reserve_ai() -> None:
        if cfg.hosted and provider(cfg) and not limiter.allow("ai", "global", limit=6, window_s=60):
            raise HTTPException(
                429,
                "AI requests are busy. Wait a minute or continue without AI.",
            )

    @app.exception_handler(RequestValidationError)
    async def invalid(_request, _exc):
        return JSONResponse(
            {"detail": "Check required fields, approved formats and confirmation."}, 422
        )

    @app.middleware("http")
    async def security_and_limits(request: Request, call_next):
        started = time.perf_counter()
        if request.method == "POST":
            length = request.headers.get("content-length", "")
            if not length.isdecimal() or int(length) > upload_limit + 65536:
                return JSONResponse(
                    {"detail": "Request too large or missing length."}, 413
                )
            ip = _client_ip(request, cfg)
            # Exempt signed webhook callbacks from the browser IP throttle.
            if request.url.path != f"{prefix}/whatsapp/webhook" and not limiter.allow(
                "post", ip, limit=40, window_s=60
            ):
                return JSONResponse({"detail": "Try again in a minute."}, 429)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        duration_ms = round((time.perf_counter() - started) * 1000, 1)
        if request.url.path.startswith(prefix):
            log_event(
                "http_request",
                method=request.method,
                path=request.url.path,
                status=response.status_code,
                latency_ms=duration_ms,
            )
        return response

    app.include_router(system.build_router(cfg), prefix=prefix)
    app.include_router(
        documents.build_router(cfg, storage, Owner, reserve_ai), prefix=prefix
    )
    app.include_router(analysis.build_router(upload_limit, storage, Owner), prefix=prefix)
    app.include_router(
        chat.build_router(cfg, storage, Owner, reserve_ai), prefix=prefix
    )
    app.include_router(whatsapp.build_router(cfg, limiter), prefix=prefix)

    from fastapi.staticfiles import StaticFiles

    dist = ROOT / "frontend/dist"
    if not cfg.hosted and dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app
