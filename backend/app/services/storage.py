"""Storage backends for dual-mode (local SQLite vs hosted stateless HMAC receipts)."""

import hashlib
import hmac
import json
import re
import secrets
import time
from typing import Protocol

from fastapi import HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy import Column, Integer, String, Text, create_engine, event, select
from sqlalchemy.orm import Session, declarative_base

from ..core.config import Settings
from ..core.logging import log_event
from ..documents import render

Base = declarative_base()


class Record(Base):
    __tablename__ = "records"
    id = Column(Integer, primary_key=True)
    owner = Column(String, index=True)
    key = Column(String, unique=True)
    kind = Column(String)
    content = Column(Text)


_RECEIPT_RE = re.compile(
    r"^v1\.([a-z_]{1,40})\.([a-f0-9]{64})\.(\d{1,12})\.([a-f0-9]{64})$"
)


class StorageBackend(Protocol):
    def save_upload(self, owner: str, type_id: str, raw: bytes) -> str: ...
    def verify_upload(
        self, owner: str, original_id: str, type_id: str | None = None
    ) -> None: ...
    def save_output(self, owner: str, kind: str, text: str, fmt: str): ...
    def get_download(self, owner: str, key: str) -> FileResponse: ...
    def get_chat_history(self, owner: str) -> list[dict]: ...
    def save_chat_exchange(self, owner: str, entry: dict) -> None: ...
    def get_case_state(self, owner: str) -> dict | None: ...
    def save_case_state(self, owner: str, state: dict) -> None: ...
    def save_feedback(self, owner: str, entry: dict) -> str: ...
    def list_feedback(self, limit: int = 100) -> list[dict]: ...


def _media_type(fmt: str) -> str:
    return (
        "application/pdf"
        if fmt == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )


class LocalSQLiteStorage:
    """Stateful disk + SQLite storage with WAL mode and SHA-256 integrity checks."""

    def __init__(self, cfg: Settings):
        self._cfg = cfg
        for folder in ["database", "uploads", "generated", "corrected"]:
            (cfg.storage / folder).mkdir(parents=True, exist_ok=True)
        db_url = cfg.resolved_database_url()
        self._engine = create_engine(db_url)
        if db_url.startswith("sqlite"):

            @event.listens_for(self._engine, "connect")
            def _configure_sqlite(dbapi_connection, _connection_record):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA busy_timeout=5000")
                cursor.close()

        Base.metadata.create_all(self._engine)

    def _save(self, owner: str, kind: str, content: str, key: str | None = None) -> str:
        key = key or secrets.token_hex(16)
        with Session(self._engine) as db:
            db.add(Record(owner=owner, key=key, kind=kind, content=content))
            db.commit()
        return key

    def _fetch(self, owner: str, key: str, kind: str) -> str:
        with Session(self._engine) as db:
            row = db.scalar(select(Record).filter_by(owner=owner, key=key, kind=kind))
            if not row:
                raise HTTPException(404, "Document unavailable.")
            return row.content

    def save_upload(self, owner: str, type_id: str, raw: bytes) -> str:
        key = secrets.token_hex(16)
        (self._cfg.storage / "uploads" / key).write_bytes(raw)
        self._save(owner, "original", hashlib.sha256(raw).hexdigest(), key)
        return key

    def verify_upload(
        self, owner: str, original_id: str, type_id: str | None = None
    ) -> None:
        digest = self._fetch(owner, original_id, "original")
        path = self._cfg.storage / "uploads" / original_id
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise HTTPException(409, "Original changed.")

    def save_output(self, owner: str, kind: str, text: str, fmt: str):
        key = secrets.token_hex(16)
        path = self._cfg.storage / kind / f"{key}.{fmt}"
        data = render(text, fmt)
        path.write_bytes(data)
        self._save(
            owner,
            "file",
            json.dumps([kind, fmt, hashlib.sha256(data).hexdigest()]),
            key,
        )
        return {"id": key, "text": text, "format": fmt}

    def get_download(self, owner: str, key: str) -> FileResponse:
        folder, fmt, digest = json.loads(self._fetch(owner, key, "file"))
        path = self._cfg.storage / folder / f"{key}.{fmt}"
        if (
            not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != digest
        ):
            raise HTTPException(409, "Document integrity check failed.")
        return FileResponse(path, filename=f"NyayaSetu-Draft.{fmt}")

    def get_chat_history(self, owner: str) -> list[dict]:
        with Session(self._engine) as db:
            rows = db.scalars(
                select(Record.content)
                .filter_by(owner=owner, kind="chat")
                .order_by(Record.id.desc())
                .limit(20)
            ).all()
            return [json.loads(x) for x in reversed(rows)]

    def save_chat_exchange(self, owner: str, entry: dict) -> None:
        self._save(owner, "chat", json.dumps(entry))

    def get_case_state(self, owner: str) -> dict | None:
        with Session(self._engine) as db:
            row = db.scalar(
                select(Record.content)
                .filter_by(owner=owner, kind="case_state")
                .order_by(Record.id.desc())
                .limit(1)
            )
            return json.loads(row) if row else None

    def save_case_state(self, owner: str, state: dict) -> None:
        key = f"state:{owner}"
        content = json.dumps(state)
        with Session(self._engine) as db:
            existing = db.scalar(
                select(Record).filter_by(owner=owner, key=key, kind="case_state")
            )
            if existing:
                existing.content = content
            else:
                db.add(Record(owner=owner, key=key, kind="case_state", content=content))
            db.commit()

    def save_feedback(self, owner: str, entry: dict) -> str:
        return self._save(owner, "feedback", json.dumps(entry))

    def list_feedback(self, limit: int = 100) -> list[dict]:
        with Session(self._engine) as db:
            rows = db.scalars(
                select(Record.content)
                .filter_by(kind="feedback")
                .order_by(Record.id.desc())
                .limit(min(max(limit, 1), 500))
            ).all()
            return [json.loads(r) for r in rows]


class HostedStatelessStorage:
    """Stateless serverless storage using versioned expiring HMAC-SHA256 receipts."""

    def __init__(self, cfg: Settings):
        self._cfg = cfg
        if cfg.receipt_secret:
            secret = cfg.receipt_secret.get_secret_value()
            if cfg.app_env == "production" and len(secret) < 32:
                log_event(
                    "weak_receipt_secret",
                    level="WARNING",
                    length=len(secret),
                )

    def _sign(self, owner: str, type_id: str, digest: str, exp: int) -> str:
        if not self._cfg.receipt_secret:
            raise HTTPException(503, "Hosted file review needs a signing secret.")
        payload = f"v1|{owner}|{type_id}|{digest}|{exp}".encode()
        return hmac.new(
            self._cfg.receipt_secret.get_secret_value().encode(),
            payload,
            "sha256",
        ).hexdigest()

    def save_upload(self, owner: str, type_id: str, raw: bytes) -> str:
        digest = hashlib.sha256(raw).hexdigest()
        exp = int(time.time()) + self._cfg.receipt_ttl_seconds
        mac = self._sign(owner, type_id, digest, exp)
        return f"v1.{type_id}.{digest}.{exp}.{mac}"

    def verify_upload(
        self, owner: str, original_id: str, type_id: str | None = None
    ) -> None:
        match = _RECEIPT_RE.fullmatch(original_id)
        if not match:
            raise HTTPException(404, "Invalid review receipt.")
        receipt_type, digest, exp_str, mac = match.groups()
        if type_id is not None and receipt_type != type_id:
            raise HTTPException(404, "Review receipt does not match document type.")
        exp = int(exp_str)
        if exp < int(time.time()):
            raise HTTPException(404, "Review receipt expired. Upload the file again.")
        expected = self._sign(owner, receipt_type, digest, exp)
        if not hmac.compare_digest(mac, expected):
            raise HTTPException(404, "Invalid review receipt.")

    def save_output(self, owner: str, kind: str, text: str, fmt: str):
        data = render(text, fmt)
        return Response(
            data,
            media_type=_media_type(fmt),
            headers={
                "Content-Disposition": f'attachment; filename="NyayaSetu-Draft.{fmt}"'
            },
        )

    def get_download(self, owner: str, key: str) -> FileResponse:
        raise HTTPException(404, "Hosted downloads are returned directly.")

    def get_chat_history(self, owner: str) -> list[dict]:
        return []

    def save_chat_exchange(self, owner: str, entry: dict) -> None:
        return None

    def get_case_state(self, owner: str) -> dict | None:
        return None

    def save_case_state(self, owner: str, state: dict) -> None:
        return None

    def save_feedback(self, owner: str, entry: dict) -> str:
        feedback_id = secrets.token_hex(8)
        log_event(
            "rag_feedback",
            id=feedback_id,
            rating=entry.get("rating"),
            topic=entry.get("topic"),
            reason=entry.get("reason"),
            mode=entry.get("mode"),
        )
        return feedback_id

    def list_feedback(self, limit: int = 100) -> list[dict]:
        return []


def build_storage(cfg: Settings) -> StorageBackend:
    return HostedStatelessStorage(cfg) if cfg.hosted else LocalSQLiteStorage(cfg)
