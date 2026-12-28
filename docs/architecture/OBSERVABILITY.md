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