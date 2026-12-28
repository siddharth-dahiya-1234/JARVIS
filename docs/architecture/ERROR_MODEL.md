# JARVIS Error and Recovery Model

## Error envelope

Every boundary returns a stable error code, safe user message, retryability, correlation/request ID and optional structured diagnostics. Raw exceptions are logged locally with redaction; they are not returned to the model or UI.

## Error classes

| Code family | Example | Retry policy |
|---|---|---|
| VALIDATION | INVALID_ARGUMENT | Never without corrected input |
| AUTHENTICATION | PROVIDER_AUTH_EXPIRED | Reconnect/refresh, then retry |
| AUTHORIZATION | PERMISSION_DENIED | Never until policy/approval changes |
| APPROVAL | APPROVAL_REQUIRED, APPROVAL_EXPIRED | Pause and request fresh approval |
| PROVIDER | PROVIDER_RATE_LIMITED | Backoff respecting provider headers |
| PROVIDER | PROVIDER_UNAVAILABLE | Bounded retry for idempotent calls |
| TIMEOUT | TOOL_TIMEOUT | Retry only if safe/idempotent |
| CANCELLED | TASK_CANCELLED | Do not retry automatically |
| RESOURCE | RESOURCE_BUDGET_EXCEEDED | Reduce load or ask user |
| STORAGE | DATABASE_BUSY, STORAGE_FULL | Bounded retry or safe stop |
| WORKER | WORKER_CRASHED | Restart worker; recover known-safe task |
| INTEGRITY | OUTPUT_VERIFICATION_FAILED | Do not report success |
| SECURITY | POLICY_VIOLATION | Deny and audit |
| INTERNAL | INTERNAL_ERROR | Correlation ID and diagnostics |

## Recovery rules
- Retry transient errors with bounded exponential backoff and jitter.
- Respect rate-limit reset/retry-after signals.
- Never automatically retry a non-idempotent side effect unless a provider idempotency key or independent verification proves it safe.
- Persist task state before external side effects.
- Use checkpoints only at boundaries where state is consistent.
- Cancel and propagate cancellation to subprocesses and streaming tasks.
- If state is ambiguous after a crash, mark NEEDS_USER instead of guessing.
- Do not turn a timeout into a success.
- A task is complete only after required output validation and postcondition checks.