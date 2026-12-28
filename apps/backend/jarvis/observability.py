from __future__ import annotations

from collections import Counter, defaultdict, deque
from contextlib import contextmanager
from contextvars import ContextVar
import logging
import re
from threading import Lock
from time import perf_counter
from typing import Any
from uuid import uuid4

import structlog

_SENSITIVE_KEY = re.compile(
    r"(authorization|cookie|password|passwd|secret|token|api[_-]?key|credential|"
    r"prompt|message|content|body|email|phone|address|file[_-]?path)",
    re.IGNORECASE,
)
_BEARER = re.compile(r"(?i)bearer\\s+[a-z0-9._~+/-]+=*")
_SECRET_ASSIGNMENT = re.compile(
    r"(?i)(api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret)"
    r"(\\s*[:=]\\s*)[^\\s,;]+"
)
_trace_context: ContextVar[dict[str, str]] = ContextVar("jarvis_trace_context", default={})


def redact_sensitive(_logger: Any, _method: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Redact sensitive structured fields and common inline credential patterns."""
    def clean(value: Any, key: str = "") -> Any:
        if _SENSITIVE_KEY.search(key):
            return "[REDACTED]"
        if isinstance(value, dict):
            return {str(k): clean(v, str(k)) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [clean(item) for item in value]
        if isinstance(value, str):
            value = _BEARER.sub("Bearer [REDACTED]", value)
            return _SECRET_ASSIGNMENT.sub(r"\\1\\2[REDACTED]", value)
        return value

    return clean(event_dict)


def configure_logging(level: str = "INFO") -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            redact_sensitive,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, level.upper(), logging.INFO)),
        cache_logger_on_first_use=False,
    )


class TraceStore:
    """Bounded, in-process request/worker spans; stores no request payloads or URLs."""

    def __init__(self, capacity: int = 500) -> None:
        self._lock = Lock()
        self._spans: deque[dict[str, Any]] = deque(maxlen=capacity)

    def start_span(self, name: str, correlation_id: str) -> dict[str, str]:
        parent = _trace_context.get()
        trace_id = parent.get("trace_id") or uuid4().hex
        span_id = uuid4().hex[:16]
        return {
            "trace_id": trace_id,
            "span_id": span_id,
            "parent_span_id": parent.get("span_id", ""),
            "correlation_id": correlation_id,
            "name": name[:120],
        }

    def activate(self, span: dict[str, str]):
        return _trace_context.set({
            "trace_id": span["trace_id"],
            "span_id": span["span_id"],
        })

    @staticmethod
    def deactivate(token) -> None:
        _trace_context.reset(token)

    def finish_span(
        self,
        span: dict[str, str],
        started: float,
        *,
        status: str,
        attributes: dict[str, Any] | None = None,
    ) -> None:
        safe_attributes = {
            key: value for key, value in (attributes or {}).items()
            if key in {"method", "route", "status_code", "error_type"}
        }
        record = {
            **span,
            "duration_ms": round((perf_counter() - started) * 1000, 2),
            "status": status,
            "attributes": safe_attributes,
        }
        with self._lock:
            self._spans.append(record)

    def snapshot(self, limit: int = 100) -> dict[str, Any]:
        with self._lock:
            spans = list(self._spans)[-max(1, min(limit, 500)):]
        return {"spans": spans, "scope": "bounded_process_local", "retained": len(spans)}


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
