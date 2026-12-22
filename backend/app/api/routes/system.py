"""System health and active provider routes."""

from fastapi import APIRouter

from ...core.config import Settings
from ...provider import provider


def build_router(cfg: Settings) -> APIRouter:
    router = APIRouter()

    @router.get("/provider")
    def active_provider():
        return {"provider": provider(cfg), **({"hosted": True} if cfg.hosted else {})}

    @router.api_route("/health", methods=["GET", "HEAD"])
    def health():
        return {"status": "ok"}

    return router
