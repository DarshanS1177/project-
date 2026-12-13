"""In-memory TTL cache and sliding-window rate limiter with graceful degradation."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Any, Optional


class TTLCache:
    """Thread-safe in-memory TTL cache."""

    def __init__(self, default_ttl: int = 600) -> None:
        self._default_ttl = default_ttl
        self._store: dict[str, tuple[float, float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, key: str, allow_stale: bool = False) -> tuple[Optional[Any], bool]:
        """Return (value, is_stale). Returns (None, False) if absent or expired and !allow_stale."""
        now = time.time()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None, False
            created_at, expires_at, val = entry
            if now <= expires_at:
                return val, False
            if allow_stale:
                return val, True
            del self._store[key]
            return None, False

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        now = time.time()
        effective_ttl = ttl if ttl is not None else self._default_ttl
        with self._lock:
            self._store[key] = (now, now + max(1, effective_ttl), value)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter."""

    def __init__(self, max_requests: int = 120, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.time()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._events[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


forecast_cache = TTLCache(default_ttl=600)
geocode_cache = TTLCache(default_ttl=86400)
api_rate_limiter = SlidingWindowRateLimiter(max_requests=120, window_seconds=60)
upstream_rate_limiter = SlidingWindowRateLimiter(max_requests=60, window_seconds=60)
