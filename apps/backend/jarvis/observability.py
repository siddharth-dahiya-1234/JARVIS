from __future__ import annotations

from collections import Counter, defaultdict
import logging
from threading import Lock
from typing import Any

import structlog


def configure_logging(level: str = "INFO") -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, level.upper(), logging.INFO)),
        cache_logger_on_first_use=True,
    )


class RequestMetrics:
    """Bounded process-local HTTP metrics; only route templates are retained."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._counts: Counter[tuple[str, str, int]] = Counter()
        self._latency: defaultdict[tuple[str, str], dict[str, float]] = defaultdict(
            lambda: {"count": 0, "total_ms": 0.0, "max_ms": 0.0}
        )

    def observe(self, method: str, route: str, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self._counts[(method, route, status_code)] += 1
            aggregate = self._latency[(method, route)]
            aggregate["count"] += 1
            aggregate["total_ms"] += duration_ms
            aggregate["max_ms"] = max(aggregate["max_ms"], duration_ms)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            counts = [
                {"method": method, "route": route, "status_code": status, "count": count}
                for (method, route, status), count in sorted(self._counts.items())
            ]
            durations = {
                f"{method} {route}": {
                    "count": int(values["count"]),
                    "total_ms": round(values["total_ms"], 2),
                    "max_ms": round(values["max_ms"], 2),
                }
                for (method, route), values in sorted(self._latency.items())
            }
        return {"requests": counts, "latency": durations, "scope": "process_local"}
