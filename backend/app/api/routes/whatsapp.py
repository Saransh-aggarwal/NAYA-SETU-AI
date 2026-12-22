"""Meta WhatsApp Cloud API verification and signed text webhook routes."""

import hmac
import re

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from starlette.concurrency import run_in_threadpool

from ...core.config import Settings
from ...core.logging import log_event
from ...retrieval import answer
from ...services.ratelimit import RateLimiter
from ...whatsapp import WhatsAppEvent

_CHALLENGE_RE = re.compile(r"^[A-Za-z0-9._-]{1,256}$")


def build_router(cfg: Settings, limiter: RateLimiter) -> APIRouter:
    router = APIRouter()

    @router.get("/whatsapp/webhook")
    def verify(
        mode: str = Query(alias="hub.mode"),
        token: str = Query(alias="hub.verify_token"),
        challenge: str = Query(alias="hub.challenge"),
    ):
        if (
            not cfg.whatsapp_verify_token
            or mode != "subscribe"
            or not _CHALLENGE_RE.fullmatch(challenge)
            or not hmac.compare_digest(
                token.encode(), cfg.whatsapp_verify_token.get_secret_value().encode()
            )
        ):
            raise HTTPException(403)
        return PlainTextResponse(challenge)

    @router.post("/whatsapp/webhook")
    async def webhook(request: Request):
        if not (
            cfg.enable_whatsapp
            and cfg.meta_app_secret
            and cfg.whatsapp_access_token
            and cfg.whatsapp_phone_number_id
            and re.fullmatch(r"v[0-9]+(?:\.[0-9]+)?", cfg.graph_version)
            and cfg.whatsapp_phone_number_id.isdigit()
        ):
            raise HTTPException(503, "WhatsApp disabled.")
        raw = await request.body()
        expected = (
            "sha256="
            + hmac.new(
                cfg.meta_app_secret.get_secret_value().encode(), raw, "sha256"
            ).hexdigest()
        )
        if not hmac.compare_digest(
            expected.encode(), request.headers.get("x-hub-signature-256", "").encode()
        ):
            raise HTTPException(403)
        try:
            events = WhatsAppEvent.model_validate_json(raw)
        except ValueError:
            raise HTTPException(400, "Invalid webhook payload.") from None
        failures = 0
        for entry in events.entry:
            for change in entry.changes:
                data = change.value
                if (
                    change.field != "messages"
                    or data.metadata.phone_number_id != cfg.whatsapp_phone_number_id
                ):
                    continue
                for message in data.messages:
                    if (
                        message.type != "text"
                        or not message.text
                        or not message.text.body.strip()
                    ):
                        continue
                    if not limiter.dedup_claim(f"wa:{message.id}", ttl_s=3600):
                        continue
                    try:
                        # No external inference or chat history for WhatsApp test traffic.
                        result = await run_in_threadpool(
                            answer, cfg, message.text.body.strip()[:1500]
                        )
                        links = "\n".join(
                            dict.fromkeys(p["url"] for p in result["sources"])
                        )
                        reply = (
                            result["answer"]
                            + "\nEducational only. Consult an advocate.\n"
                            + links
                        )
                        async with httpx.AsyncClient(timeout=10) as client:
                            response = await client.post(
                                f"https://graph.facebook.com/{cfg.graph_version}/{cfg.whatsapp_phone_number_id}/messages",
                                headers={
                                    "Authorization": "Bearer "
                                    + cfg.whatsapp_access_token.get_secret_value()
                                },
                                json={
                                    "messaging_product": "whatsapp",
                                    "to": message.sender,
                                    "type": "text",
                                    "text": {"body": reply[:4096]},
                                },
                            )
                            response.raise_for_status()
                    except httpx.HTTPError as exc:
                        limiter.dedup_release(f"wa:{message.id}")
                        failures += 1
                        log_event(
                            "whatsapp_delivery_failed",
                            level="WARNING",
                            error=type(exc).__name__,
                        )
        if failures:
            raise HTTPException(502, "WhatsApp delivery failed.")
        return {"status": "ok"}

    return router
