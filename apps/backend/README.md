# JARVIS Backend

## Requirements
- Windows 10/11 (64-bit)
- Python 3.14.11 (pinned in `.python-version`)
- A virtual environment

## Development

From this directory:

```powershell
uv sync --locked --extra dev
# Optional: uv sync --locked --extra dev --extra pdf --extra ai --extra voice
$env:JARVIS_DATA_DIR = "..\..\data"
uvicorn jarvis.app:app --host 127.0.0.1 --port 8765 --reload
```

Open http://127.0.0.1:8765/docs for the local API documentation.

## API key storage

For credential writes through the API, configure a long random `JARVIS_LOCAL_TOKEN` locally and send it as `X-Jarvis-Session`. Without it, credential API writes are intentionally locked. The hidden-input CLI setup path does not need this API token. Workspace file listing, search, and content reads also require this token because workspace files may contain private information. Those endpoints fail closed with `503` when the token is not configured and reject missing or invalid session headers with `401`.

Provider keys are written to the OS credential backend through Python keyring. They are not stored in SQLite or source files. Use the provider credential endpoint only over the local desktop session. Never put keys in GitHub, screenshots, logs or chat.

## Sensitive tool approvals

Sensitive tools must be registered with an appropriate permission class. A caller cannot pass an `approved=true` flag. Instead, the local client creates an approval request for the exact tool and arguments, the user explicitly approves it using the local session token, and execution consumes that approval once. Requests expire after five minutes by default, can be explicitly rejected, and cannot be reused for different arguments or a different tool. Tool arguments are schema-validated before the approval request is created. Approval creation, approval/rejection, expiry, successful consumption, and denied replay/mismatch attempts are recorded in the audit log without storing argument values.

- `GET /api/v1/approvals`
- `GET /api/v1/audit` (redacted approval/security events)
- `POST /api/v1/approvals`
- `POST /api/v1/approvals/{approval_id}/approve`
- `POST /api/v1/approvals/{approval_id}/reject`
- `POST /api/v1/tools/{tool_id}/execute` with the returned `approval_id`

Approval endpoints and sensitive execution require `X-Jarvis-Session`. Configure `JARVIS_LOCAL_TOKEN` as a long random local secret. The current built-in registry still contains only the safe UTC-time tool; no external side-effect tool is enabled yet.

## Tests

```powershell
pip install -e ".[dev]"
pytest
ruff check .
```

This backend now supports provider-backed chat, explicit background task execution, and bounded multi-agent reasoning workflows. On backend startup, any task left in `RUNNING` by a previous process is marked `FAILED` with an `INTERRUPTED_BY_RESTART` result; active specialist steps are marked failed and not-yet-started steps are skipped. This makes interruption visible and safely rerunnable, but does not resume model execution automatically. The orchestrator creates a 1–5 step specialist plan, validates agent IDs, runs each specialist sequentially, persists step status and results, and synthesizes the final answer. This is model-only orchestration for now: external tool execution, browser control, desktop automation, and durable recovery after a process crash are separate upcoming milestones.
