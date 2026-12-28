# JARVIS Observability and Diagnostics

## Goals
Expose truthful operational state to the user and help developers diagnose issues without leaking private content.

## Signals
- Structured local logs.
- Traces across API request, orchestrator, agent handoff, tool, worker and provider.
- Metrics for latency, failures, task durations, queue depth, model usage, audio latency and resource consumption.
- Health/readiness state for every registered service.
- Audit events for consequential actions.

## Correlation
Every user request receives request and correlation IDs. A task and all child steps inherit the correlation ID. Worker messages carry both task and correlation IDs.

## Redaction
Never log:
- API keys, OAuth tokens, passwords or cookies.
- Full email/document/file bodies by default.
- Raw microphone audio unless the user explicitly records it.
- Private URLs with embedded tokens.
- Sensitive file paths where a user-enabled privacy setting requires redaction.

Log safe metadata such as provider, model alias, latency, units, error code, tool ID and result status.

## Health contract
States: NOT_CONFIGURED, STARTING, READY, DEGRADED, UNAVAILABLE, FAILED, STOPPED.

Health checks must not cause side effects. Readiness is distinct from liveness. A provider not configured should show NOT_CONFIGURED, not FAILED.

## User-facing diagnostics
The dashboard should show:
- Backend and frontend versions.
- Service state and reason.
- Connected provider state (never secrets).
- CPU/RAM/disk and model load.
- Active tasks and worker queues.
- Recent errors with correlation IDs.
- Safe export of diagnostic bundle after preview.

Telemetry export is off by default unless the user opts in. Local diagnostics remain available without external telemetry.

## Implemented baseline (2026-12-28)

- Backend request logs are JSON and include request/correlation/trace identifiers, HTTP method, route template, status and duration.
- Request bodies, query strings, authorization headers, credentials and file paths are not logged. Structured fields with sensitive names are redacted; common inline bearer and key/token/password assignments are masked.
- Exception logging records the exception class rather than raw exception text or traceback.
- Accepts validated `X-Request-ID` and `X-Correlation-ID` values; invalid or missing values are replaced with generated opaque IDs. Responses return `X-Request-ID`, `X-Correlation-ID` and `X-Trace-ID`.
- Bounded HTTP request spans retain at most 500 spans in process memory. No payloads, full URLs or user text are stored.
- `GET /api/v1/metrics` returns bounded process-local HTTP counts and aggregate latency by route template.
- `GET /api/v1/diagnostics` is session-protected and includes service readiness, runtime budgets, resource aggregates, rate-window counts, HTTP metrics and the bounded trace snapshot. It excludes credentials, request bodies and filesystem paths.

## Explicit remaining gaps

The current trace implementation is process-local HTTP request tracing, not distributed tracing. Worker/task spans, orchestrator/agent/provider child spans, cross-process propagation and an OTLP exporter remain outstanding. Metrics are process-local and do not yet include full provider cost/usage, worker queue histograms or long-term retention. Diagnostics are generated on demand and are not uploaded automatically; users should review an export before sharing it because operational metrics can reveal approximate resource capacity and service configuration.
