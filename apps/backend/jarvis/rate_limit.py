from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from time import monotonic


class RateLimitExceeded(RuntimeError):
    pass


class SlidingWindowRateLimiter:
    """Process-wide bounded request limiter with per-key sliding windows."""

    def __init__(self, limit: int, window_seconds: float = 60.0) -> None:
        if limit < 1 or window_seconds <= 0:
            raise ValueError("Rate limit and window must be positive.")
        self.limit = limit
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def acquire(self, key: str) -> None:
        now = monotonic()
        async with self._lock:
            events = self._events[key]
            while events and now - events[0] >= self.window_seconds:
                events.popleft()
            if len(events) >= self.limit:
                raise RateLimitExceeded(
                    f"The {key} request budget is exhausted; retry after the current window."
                )
            events.append(now)

    async def snapshot(self) -> dict[str, int]:
        now = monotonic()
        async with self._lock:
            for key, events in list(self._events.items()):
                while events and now - events[0] >= self.window_seconds:
                    events.popleft()
                if not events:
                    self._events.pop(key, None)
            return {key: len(events) for key, events in self._events.items()}
