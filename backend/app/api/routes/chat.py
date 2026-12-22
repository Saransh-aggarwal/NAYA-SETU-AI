"""Legal Q&A chat and privacy-safe structured feedback voting routes."""

import hashlib
from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from ...core.config import Settings
from ...core.logging import log_event
from ...retrieval import answer
from ...services.context import CaseState
from ...services.storage import StorageBackend


class Chat(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    previous: str = Field(default="", max_length=1500)
    question: str = Field(min_length=1, max_length=1500)
    consent: bool = False
    case_state: CaseState | None = None


class Feedback(BaseModel):
    """Structured user vote stored for offline RAG evaluation (never mutates live law)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=1500)
    rating: Literal["up", "down"]
    topic: str | None = Field(default=None, max_length=40)
    mode: str = Field(default="", max_length=80)
    reason: Literal[
        "",
        "wrong_topic",
        "missing_state_rule",
        "broken_link",
        "unclear_wording",
        "helpful",
    ] = ""


def build_router(
    cfg: Settings,
    storage: StorageBackend,
    owner_dep,
    reserve_ai: Callable[[], None],
) -> APIRouter:
    router = APIRouter()

    @router.get("/chat")
    def messages(owner: owner_dep):
        return storage.get_chat_history(owner)

    @router.post("/chat")
    def chat(body: Chat, owner: owner_dep):
        if cfg.hosted:
            if body.consent:
                reserve_ai()
            result = answer(
                cfg,
                body.question,
                body.previous,
                body.consent,
                case_state=body.case_state,
            )
        else:
            old = storage.get_chat_history(owner)
            stored_state_raw = storage.get_case_state(owner)
            active_state = (
                body.case_state
                if body.case_state is not None
                else (
                    CaseState.model_validate(stored_state_raw)
                    if stored_state_raw
                    else None
                )
            )
            result = answer(
                cfg,
                body.question,
                old[-1]["question"] if old else "",
                body.consent,
                case_state=active_state,
            )
            storage.save_chat_exchange(
                owner, {"question": body.question, **result}
            )
            if "case_state" in result:
                storage.save_case_state(owner, result["case_state"])
        log_event(
            "chat_answered",
            topic=result.get("topic"),
            mode=result.get("mode"),
            has_sources=bool(result.get("sources")),
            carried_over=result.get("retrieval", {}).get("carried_over", False),
        )
        return result

    @router.post("/feedback")
    def submit_feedback(body: Feedback, owner: owner_dep):
        # Store only a hash of the question rather than raw user text.
        query_hash = hashlib.sha256(body.question.lower().encode()).hexdigest()[:16]
        entry = {
            "query_hash": query_hash,
            "rating": body.rating,
            "topic": body.topic,
            "mode": body.mode,
            "reason": body.reason,
        }
        feedback_id = storage.save_feedback(owner, entry)
        return {"id": feedback_id, "status": "recorded"}

    @router.get("/feedback")
    def feedback_summary(owner: owner_dep):
        items = storage.list_feedback(limit=200)
        up = sum(1 for item in items if item.get("rating") == "up")
        down = sum(1 for item in items if item.get("rating") == "down")
        by_reason: dict[str, int] = {}
        for item in items:
            reason = item.get("reason") or "unspecified"
            by_reason[reason] = by_reason.get(reason, 0) + 1
        return {"total": len(items), "up": up, "down": down, "by_reason": by_reason}

    return router
