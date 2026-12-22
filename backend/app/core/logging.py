"""Structured JSON event logging without PII, credentials, or raw prompts."""

import json
import logging
import sys
import time
from typing import Any

_LOGGER = logging.getLogger("nyayasetu")


def configure_logging(level: str = "INFO") -> None:
    if not _LOGGER.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        _LOGGER.addHandler(handler)
        _LOGGER.propagate = False
    numeric = getattr(logging, level.upper(), logging.INFO)
    _LOGGER.setLevel(numeric)


def log_event(event: str, *, level: str = "INFO", **fields: Any) -> None:
    """Emit one structured JSON log line for observability."""
    payload = {
        "ts": round(time.time(), 3),
        "event": event,
        **{k: v for k, v in fields.items() if v is not None},
    }
    numeric = getattr(logging, level.upper(), logging.INFO)
    _LOGGER.log(numeric, json.dumps(payload, default=str))
