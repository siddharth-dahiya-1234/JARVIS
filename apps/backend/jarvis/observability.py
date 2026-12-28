from __future__ import annotations

from collections import Counter, defaultdict
from threading import Lock
from time import perf_counter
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
        wrapper_class=structlog.make_filtering_bound_logger(level.upper()),
        cache_logger_on_first_use=True,
    )


class RequestMetrics:
    """Small process-local HTTP metrics registry; it stores route templates only."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._counts: Counter[tuple[str, str, int]] = Counter()
        self._durations: defaultdict[tuple[str, str], list[float]] = defaultdict(list)

    def observe(self, method: str, route: str, status_code: int, duration_ms: float) -> None:
        key = (method, route, status_code)
        with self._lock:
            self._counts[key] += 1
            self._durations[(method, route)].append(duration_ms)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            counts = [
                {"method": method, "route": route, "status_code": status, "count": count}
                for (method, route, status), count in sorted(self._counts.items())
            ]
            durations = {
                f"{method} {route}": {
                    "count": len(values),
                    "total_ms": round(sum(values), 2),
                    "max_ms": round(max(values), 2),
                }
                for (method, route), values in sorted(self._durations.items())
            }
        return {"requests": counts, "latency": durations, "scope": "process_local"}
