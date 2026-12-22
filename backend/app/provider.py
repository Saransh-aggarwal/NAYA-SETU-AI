"""Choose one endpoint and its matching credential, with pooled clients and no cross-provider retries."""

import hashlib
from threading import Lock

from .core.config import Settings

_CLIENT_CACHE: dict[tuple[int, str, str, str], object] = {}
_CACHE_LOCK = Lock()


def provider(cfg: Settings) -> str | None:
    if not cfg.enable_ai or not cfg.ai_model:
        return None
    if (
        cfg.ai_provider == "gemini"
        and cfg.gemini_api_key
        and cfg.ai_model.startswith("gemini-")
    ):
        return "Gemini"
    if (
        cfg.ai_provider == "openai"
        and cfg.openai_api_key
        and not cfg.ai_model.startswith("gemini-")
    ):
        return "OpenAI"
    return None


def client_for(cfg: Settings):
    import openai

    name = provider(cfg)
    if name == "Gemini":
        key = cfg.gemini_api_key
        url = "https://generativelanguage.googleapis.com/v1beta/openai/"
    elif name == "OpenAI":
        key = cfg.openai_api_key
        url = "https://api.openai.com/v1/"
    else:
        raise ValueError("AI provider unavailable")
    secret = key.get_secret_value()
    cache_key = (
        id(openai.OpenAI),
        name,
        url,
        hashlib.sha256(secret.encode()).hexdigest(),
    )
    with _CACHE_LOCK:
        cached = _CLIENT_CACHE.get(cache_key)
        if cached is not None:
            return cached
        client = openai.OpenAI(api_key=secret, base_url=url, timeout=20, max_retries=0)
        if len(_CLIENT_CACHE) > 8:
            _CLIENT_CACHE.clear()
        _CLIENT_CACHE[cache_key] = client
        return client
