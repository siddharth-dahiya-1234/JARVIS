# JARVIS API and Tool Contracts

This document describes the implemented versioned contract baseline and the remaining planned surface. API contract version: `1.1.0`; event protocol version: `1.0.0`; SQLite schema version: `3`. `GET /api/v1/contracts` publishes the runtime manifest and registered tool contract versions. Shared TypeScript interfaces live in `apps/desktop/frontend/src/api-contracts.ts`.

## API conventions
- Bind service API to 127.0.0.1 only.
- Require an unpredictable per-installation session secret for local clients.
- Use JSON request/response payloads and stable error codes.
- Version routes under `/api/v1`.
- Stream lifecycle and task events over `WS /api/v1/events`; authenticate with a first-frame `{type: auth, token}` message within five seconds (never put the session token in a URL).
- WebSocket delivery is at-least-once. Consumers deduplicate by `event_id`; the backend acknowledges an outbox row only after sending it.
- Include `request_id`, `correlation_id` and, where applicable, `task_id`; HTTP responses echo validated `X-Request-ID` and `X-Correlation-ID` and return `X-Trace-ID`.
- Enforce request size, timeout and concurrency limits.
- Never expose raw provider credentials or sensitive OS details.

## Initial endpoint groups

| Route | Method | Purpose |
|---|---|---|
| /api/v1/contracts | GET | API, event and database schema versions plus tool contracts |
| /api/v1/health | GET | Backend health with stable reason codes |
| /api/v1/services | GET | Service registry health |
| /api/v1/conversations | GET/POST | List/create conversations |
| /api/v1/conversations/{id} | GET/DELETE | Inspect/delete conversation |
| /api/v1/conversations/{id}/messages | POST | Send a user message |
| /api/v1/tasks | GET/POST | List/create tasks |
| /api/v1/tasks/{id} | GET | Task state and progress |
| /api/v1/tasks/{id}/cancel | POST | Request task cancellation |
| /api/v1/approvals | GET | Pending approvals |
| /api/v1/approvals/{id}/decision | POST | Approve/reject an exact action |
| /api/v1/memory/search | POST | Search user memory |
| /api/v1/memory | GET/POST | Inspect/create memory under policy |
| /api/v1/memory/{id} | PATCH/DELETE | Correct/delete memory |
| /api/v1/integrations | GET | Connection status |
| /api/v1/integrations/{id}/connect | POST | Begin provider connection |
| /api/v1/integrations/{id}/disconnect | POST | Disconnect/revoke |
| /api/v1/settings | GET/PATCH | Read/update validated settings |
| /api/v1/events | WS | First-frame-authenticated event stream backed by durable outbox |
| /api/v1/settings | GET/PATCH | Session-protected validated user settings |
| /api/v1/settings/export | GET | Export versioned non-secret settings bundle |
| /api/v1/settings/import | POST | Validate and import versioned non-secret settings bundle |
| /api/v1/metrics | GET | Session-protected process-local HTTP metrics |
| /api/v1/diagnostics | GET | Session-protected sanitized diagnostic export |

## Error envelope

```json
{
  "error": {
    "code": "PERMISSION_REQUIRED",
    "message": "This operation requires approval.",
    "retryable": false,
    "request_id": "opaque-id"
  }
}
```

Do not return stack traces, provider secrets, file contents or raw authorization headers to clients.

## Tool contract

A tool has:
- `tool_id`, `version`, `name`, `description`
- strict JSON input and output schemas
- owning module and execution target
- permission class and resource scope
- read/write/destructive side-effect classification
- timeout, cancellation and retry policy
- idempotency declaration
- health/availability state
- audit classification

## Tool execution envelope

```json
{
  "tool_id": "files.search",
  "tool_version": "1",
  "arguments": {"query": "recent project report", "scope": "approved_workspace"},
  "task_id": "opaque-task-id",
  "correlation_id": "opaque-correlation-id"
}
```

The backend validates the schema and authorization before dispatch. A tool cannot self-authorize. Arguments are canonicalized and hashed for approval binding. Output is schema-validated and independently verified where possible.

## Event envelope

```json
{
  "event_id": "opaque-id",
  "event_type": "task.progress",
  "occurred_at": "UTC ISO-8601",
  "correlation_id": "opaque-id",
  "task_id": "opaque-id",
  "payload": {"step": "research", "progress": 0.4}
}
```

Payloads must be redacted and sized. Durable events are committed to the outbox before UI publication.

## Implemented routes (initial vertical slice)

- `GET /api/v1/health`
- `GET /api/v1/services`
- `GET /api/v1/providers`
- `PUT/DELETE /api/v1/providers/{provider_id}/credential` (requires local session token)
- `POST /api/v1/chat` (provider-backed, persistent conversation history)
- `GET/POST /api/v1/tasks`
- `GET /api/v1/tasks/{task_id}`
- `POST /api/v1/tasks/{task_id}/execute` (single-model background execution)
- `POST /api/v1/tasks/{task_id}/orchestrate` (planner + specialist-agent delegation + synthesis)
- `GET /api/v1/tasks/{task_id}/steps` (durable specialist-step state and outputs)
- `GET /api/v1/agents`
- `GET /api/v1/tools`
- `GET /api/v1/approvals` (requires local session token)
- `GET /api/v1/audit` (redacted security audit history; requires local session token)
- `POST /api/v1/approvals` (creates a short-lived, argument-bound approval request; requires local session token)
- `POST /api/v1/approvals/{approval_id}/approve` (explicit user approval; requires local session token)
- `POST /api/v1/approvals/{approval_id}/reject` (explicit user rejection; requires local session token)
- `POST /api/v1/tools/{tool_id}/execute` (sensitive tools require and consume a matching one-time approval)
- `POST /api/v1/memory`
- `POST /api/v1/memory/search`
- `DELETE /api/v1/memory/{memory_id}`
- `GET /api/v1/conversations`
- `GET /api/v1/conversations/{conversation_id}/messages`
- `GET /api/v1/files`
- `POST /api/v1/files/search`
- `GET /api/v1/files/content`

Workspace file endpoints (`GET /api/v1/files`, `POST /api/v1/files/search`, and `GET /api/v1/files/content`) require the same `X-Jarvis-Session` token. They return `503` when no local token is configured and `401` for a missing or invalid token. Workspace contents are private data; do not expose these routes without local-session authentication.

 On backend startup, tasks left in `RUNNING` after a process interruption are marked `FAILED` with code `INTERRUPTED_BY_RESTART`; running specialist steps are marked failed and queued specialist steps are skipped. This is recovery-state reconciliation, not automatic continuation of provider calls. Task execution is available as an explicit background operation. The single-model runner submits the saved goal to the selected provider. The multi-agent runner asks a planning model for a bounded 1–5 step JSON plan, validates each specialist against the agent catalogue, executes the specialist steps sequentially, persists every step state/output, and synthesizes the findings. These agents currently perform model-only reasoning. A single-use approval broker is now implemented for future sensitive tools: approvals expire, are bound to the exact tool and canonicalized arguments, validate arguments before presenting the request, support explicit rejection, require the local session token for decisions, and are consumed before execution to prevent replay. Lifecycle decisions and denied replay/mismatch attempts are recorded in a redacted audit log that excludes argument values. The current built-in tool catalog still contains only a safe UTC-time tool, so browser actions, desktop control, and other external side effects are not yet available. The agent catalogue defines specialist roles but does not yet provide full autonomous agent execution.


## Task execution and cancellation

- `POST /api/v1/tasks/{task_id}/execute` and `POST /api/v1/tasks/{task_id}/orchestrate` claim work atomically and schedule a cancellable backend task.
- `POST /api/v1/tasks/{task_id}/cancel` requires the local session and cancels only tasks in `QUEUED` or `RUNNING`.
- Cancellation is a terminal compare-and-set transition. A late worker cannot replace a cancelled result with success or failure.
- Completed, failed, or already-cancelled tasks return HTTP 409 when cancellation is requested.
- Backend shutdown cancels in-memory workers without misreporting them as user-cancelled; interrupted running tasks are recovered as failed on the next startup.


## Versioning and event delivery implementation

- Tool definitions publish `contract_version` (currently `1.0.0`) from the tool registry.
- The TypeScript client consumes shared interfaces for service health, event envelopes and diagnostics.
- Database migrations use SQLite `PRAGMA user_version` plus the `schema_version` ledger. Applied versions are append-only; a newer database version fails startup rather than silently downgrading.
- `event_outbox` stores bounded JSON event envelopes. Task creation/start/completion/failure/cancellation enqueue durable events. The desktop connects with a bounded first-frame session handshake and reconnects with heartbeats.
- Delivery is at-least-once, not exactly-once. A crash after socket send but before acknowledgement can replay an event; clients must deduplicate by `event_id`.
- The current event set is task lifecycle only. Streaming chat tokens, specialist step progress, durable multi-client consumer offsets and retention/compaction are future work.


Settings import/export is schema-versioned and excludes provider credentials, local session tokens, filesystem locations and machine identifiers. Imported values are validated by strict Pydantic models before persistence. Runtime settings are stored in SQLite and revalidated at startup.


## Generated frontend API contracts

The full OpenAPI schema is exported from the FastAPI application using `scripts/export_openapi.py`. The Windows `Generate API TypeScript contracts` workflow runs `openapi-typescript` against that live schema and commits `apps/desktop/frontend/src/openapi.generated.d.ts`. The handwritten `api-contracts.ts` remains the stable ergonomic application layer; generated declarations provide coverage for every registered OpenAPI path, operation and schema. Regenerate whenever backend routes or Pydantic API models change.

## Runtime budget and diagnostics additions

- `GET /api/v1/diagnostics` includes process-local CPU, memory, disk and optional NVIDIA GPU memory aggregates; current provider/network rate-window counts; HTTP metrics; and bounded HTTP/task-worker traces.
- `GET /api/v1/metrics` remains a process-local HTTP aggregate.
- Resource thresholds and admission behaviour are documented in `docs/architecture/RESOURCE_BUDGETS.md`.
- Diagnostics never include credentials, request bodies, host names, serial numbers or filesystem paths.


## Central AI brain additions (API 1.1.0)

- `POST /api/v1/chat/stream` provides provider-native Server-Sent Event deltas with `meta`, `delta`, `done` and `error` events. Client disconnect cancels generation; partial responses are not persisted. Idempotency keys support safe replay.
- `POST /api/v1/brain/route` exposes deterministic intent routing without performing side effects.
- `GET /api/v1/models` reports model capability and provider health. Streaming is advertised only where the adapter exists; native model tool calling and vision are not advertised.
- Chat responses include intent, provenance, context-token estimates, latency, normalized token usage when provider-reported, fallback status and an explicit pricing-estimate status. Cost remains unavailable until reviewed model price data is configured.
- Schema v2 adds persistent conversation summaries, typed plan dependency/checkpoint/budget fields and idempotency records. Schema v3 adds structured project-scoped memory records, provenance, expiry, supersession and rebuildable local vector indexes.
