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