"""Bounded in-memory and optional Upstash Redis rate limiting and deduplication."""

import time
from collections import OrderedDict, deque
from threading import Lock
from typing import Protocol

import httpx

from ..core.config import Settings
from ..core.logging import log_event


class RateLimiter(Protocol):
    def allow(self, bucket: str, key: str, limit: int, window_s: int = 60) -> bool: ...
    def dedup_claim(self, key: str, ttl_s: int = 3600) -> bool: ...
    def dedup_release(self, key: str) -> None: ...


class MemoryRateLimiter:
    """Thread-safe LRU-bounded sliding-window limiter and TTL deduplication store."""

    def __init__(self, max_keys: int = 4096, max_dedup: int = 1024):
        self._max_keys = max_keys
        self._max_dedup = max_dedup
        self._hits: OrderedDict[str, deque[float]] = OrderedDict()
        self._dedup: OrderedDict[str, float] = OrderedDict()
        self._lock = Lock()

    def allow(self, bucket: str, key: str, limit: int, window_s: int = 60) -> bool:
        now = time.monotonic()
        full_key = f"{bucket}:{key}"
        with self._lock:
            q = self._hits.get(full_key)
            if q is None:
                while len(self._hits) >= self._max_keys:
                    self._hits.popitem(last=False)
                q = deque()
                self._hits[full_key] = q
            else:
                self._hits.move_to_end(full_key)
            while q and q[0] < now - window_s:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True

    def dedup_claim(self, key: str, ttl_s: int = 3600) -> bool:
        now = time.monotonic()
        with self._lock:
            # Prune expired entries lazily.
            expired = [k for k, exp in self._dedup.items() if exp <= now]
            for k in expired:
                self._dedup.pop(k, None)
            if key in self._dedup and self._dedup[key] > now:
                return False
            while len(self._dedup) >= self._max_dedup:
                self._dedup.popitem(last=False)
            self._dedup[key] = now + ttl_s
            return True

    def dedup_release(self, key: str) -> None:
        with self._lock:
            self._dedup.pop(key, None)


class UpstashRedisRateLimiter:
    """Serverless HTTP Redis adapter with graceful fallback to MemoryRateLimiter."""

    def __init__(self, url: str, token: str, fallback: MemoryRateLimiter | None = None):
        self._url = url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {token}"}
        self._fallback = fallback or MemoryRateLimiter()

    def _pipeline(self, commands: list[list[str | int]]) -> list[dict] | None:
        try:
            response = httpx.post(
                f"{self._url}/pipeline",
                headers=self._headers,
                json=commands,
                timeout=3.0,
            )
            response.raise_for_status()
            data = response.json()
            return data if isinstance(data, list) else None
        except (httpx.HTTPError, ValueError) as exc:
            log_event("redis_fallback", level="WARNING", error=type(exc).__name__)
            return None

    def allow(self, bucket: str, key: str, limit: int, window_s: int = 60) -> bool:
        window_id = int(time.time()) // window_s
        redis_key = f"nyaya:rl:{bucket}:{key}:{window_id}"
        res = self._pipeline([["INCR", redis_key], ["EXPIRE", redis_key, window_s + 5]])
        if res is None or not res or "result" not in res[0]:
            return self._fallback.allow(bucket, key, limit, window_s)
        try:
            return int(res[0]["result"]) <= limit
        except (TypeError, ValueError):
            return self._fallback.allow(bucket, key, limit, window_s)

    def dedup_claim(self, key: str, ttl_s: int = 3600) -> bool:
        redis_key = f"nyaya:dedup:{key}"
        res = self._pipeline([["SET", redis_key, "1", "NX", "EX", ttl_s]])
        if res is None or not res or "result" not in res[0]:
            return self._fallback.dedup_claim(key, ttl_s)
        return res[0]["result"] == "OK"

    def dedup_release(self, key: str) -> None:
        redis_key = f"nyaya:dedup:{key}"
        res = self._pipeline([["DEL", redis_key]])
        if res is None:
            self._fallback.dedup_release(key)


def build_rate_limiter(cfg: Settings) -> RateLimiter:
    memory = MemoryRateLimiter()
    if cfg.upstash_redis_rest_url and cfg.upstash_redis_rest_token:
        return UpstashRedisRateLimiter(
            cfg.upstash_redis_rest_url,
            cfg.upstash_redis_rest_token.get_secret_value(),
            fallback=memory,
        )
    return memory
