# JARVIS Service Registry

This registry assigns each planned service an owner module and responsibility. It is the inventory of services, not a claim that they are implemented.

## Core and orchestration

| Service | Owner | Responsibility |
|---|---|---|
| Application lifecycle | core.lifecycle | Startup, shutdown, health |
| Configuration | core.configuration | Typed settings and validation |
| Local API | core.api | REST, WebSocket events, session handling |
| Contracts | core.contracts | Versioned request/response schemas |
| Orchestrator | core.orchestrator | Intent, context and routing |
| Planner | core.planner | Task graph and dependencies |
| Agent manager | core.agent_manager | Agent lifecycle and handoffs |
| Model router | core.model_router | Provider selection and fallback |
| Tool registry | core.tool_registry | Discover and validate tools |
| Authorization | core.authorization | Policy checks independent of models |
| Approval manager | core.approval | Human confirmation workflow |
| Event bus | core.event_bus | Typed events and durable outbox |
| Task engine | core.task_engine | Durable execution state |
| Scheduler | core.scheduler | Time-based triggers |
| Memory | core.memory | Ingestion, retrieval and lifecycle |
| Notifications | core.notification | User alerts and quiet hours |
| Audit | core.audit | Consequential action records |
| Telemetry | core.telemetry | Traces, metrics and diagnostics |

## Capability modules

| Module | Services |
|---|---|
| voice | Audio capture, wake word, VAD, session manager, STT, TTS, barge-in |
| vision | Screenshot, OCR, image/video ingestion, visual understanding |
| research | Search, page reader, PDF reader, source verifier, citation manager, report generator |
| browser | Browser lifecycle, profiles, tabs, navigation, forms, downloads, uploads |
| desktop | UI Automation, windows, keyboard, mouse, clipboard, display, volume, power, notifications |
| files | File index, search, copy/move/rename, duplicate detector, storage monitor, backup |
| documents | PDF, DOCX, XLSX, PPTX and media parsing/generation adapters |
| coding | Workspace manager, Git, test runner, dependency manager, sandbox |
| productivity | Tasks, reminders, calendar adapters, routines, daily briefing |
| communication | Email read/search, draft, send-after-approval, inbox organization |
| media | Spotify, YouTube, local media, Windows playback controls |
| information | Weather, news, maps, routes, traffic, sports, time, currency, computation |
| smart_home | Home Assistant, MQTT, device registry, state subscription |
| system_admin | CPU/RAM/disk/network/process monitor, maintenance policies |
| workflow | Workflow definitions, trigger manager, execution graph |
| interface | Dashboard, conversation, HUD, task monitor, settings, developer console |

## Worker processes

Workers are isolated only where risk or runtime behavior warrants it:

- Native Windows UI Automation helper.
- Browser automation worker.
- Low-privilege code execution sandbox.
- Audio capture/model worker when native libraries require isolation.
- Heavy model inference worker when memory/GPU isolation is useful.
- File processing worker for untrusted or resource-intensive documents.

## Tool registration requirements

Every callable tool must define:

- Stable ID and version.
- Description and input/output JSON schema.
- Owner module and execution target.
- Permission class and resource scopes.
- Side-effect classification.
- Timeout and cancellation support.
- Retry/idempotency declaration.
- Health/availability state.
- Audit classification.

## Service health contract

Each service reports one of:

- `NOT_CONFIGURED`
- `STARTING`
- `READY`
- `DEGRADED`
- `UNAVAILABLE`
- `FAILED`
- `STOPPED`

Health responses include a stable reason code and safe diagnostic details. Never expose secrets or raw sensitive provider responses in health output.

## Runtime health implementation

The backend `GET /api/v1/health` and `GET /api/v1/services` now report the current implemented foundation and explicit `NOT_CONFIGURED` states for planned-but-unavailable modules. Every entry includes a stable `reason_code`; messages describe why a service is ready or unavailable rather than implying that every roadmap capability is live.

Implemented-ready service IDs currently include: `backend`, `database`, `credential_vault`, `model_router`, `central_ai_brain` (when a provider is configured), `memory`, `multi_agent`, `task_engine`, `event_stream`, `files_storage`, `security_permissions`, `desktop_interface`, and `browser_research`. Voice readiness depends on optional local speech dependencies.

The registry reports interactive browser automation, native desktop automation, vision, multimodal, coding, communication, media, live-information, smart-home, proactive-intelligence, system-administration telemetry and workflow automation as `NOT_CONFIGURED` until their real adapters and acceptance tests exist. Productivity is `DEGRADED`: local reminders support daily, weekdays, weekly and monthly recurrence, snooze and opt-in notifications while the app is running; external calendar sync and OS-level delivery while the app is closed remain unavailable.

The diagnostics export is authenticated and excludes credentials, request bodies and filesystem paths. Metrics are process-local HTTP request counts and latency aggregates; distributed tracing, long-term metrics retention and full per-worker resource telemetry are not yet implemented.
