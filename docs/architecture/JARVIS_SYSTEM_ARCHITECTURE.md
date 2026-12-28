# J.A.R.V.I.S. — System Architecture Baseline

**Status:** Architecture baseline for implementation  
**Target:** Windows desktop PC only (initial release)  
**Repository:** https://github.com/siddharth-dahiya-1234/JARVIS  
**Scope:** All 21 product systems remain in scope. Delivery is staged; scope is not reduced.

## 1. Product definition

JARVIS is a Windows-first, voice-first, multimodal personal AI desktop assistant. It combines conversational intelligence, long-term memory, specialist agents, browser and desktop automation, document and media understanding, personal productivity, external integrations, system diagnostics, smart-home connectivity, proactive workflows, and a secure desktop interface.

The first release targets one Windows PC and one primary local user. Mobile is explicitly out of scope for this release, but cross-platform expansion must not require rewriting the domain or agent layers.

## 2. Non-negotiable architecture principles

1. Modular monolith first; isolate only workloads requiring process, privilege, failure, or resource isolation.
2. AI proposes and plans; deterministic services validate and execute.
3. Every tool is typed, registered, permission-checked, observable, timeout-bounded, and testable.
4. The backend is the security authority. Frontend controls and model instructions are never authorization boundaries.
5. Local-first storage for user data, memory, task state, settings, and audit records.
6. Cloud and local models are interchangeable through provider adapters.
7. Voice, audio capture, wake-word detection, and UI remain responsive independently of slow model calls.
8. Long-running tasks are durable, cancellable, resumable when safe, and observable.
9. External content (web pages, emails, documents, images) is untrusted data, never privileged instructions.
10. No feature is complete without acceptance tests, failure handling, and user-facing diagnostics.
11. Optional provider outage must not make unrelated product capabilities unavailable.
12. No credentials, private keys, or user data are committed to Git.

## 3. System context and runtime topology

```text
+--------------------------------------------------------------+
| Tauri 2 desktop shell / React + TypeScript UI                |
| Dashboard | Conversation | Voice | Tasks | Memory | Settings |
+-----------------------------+--------------------------------+
                              | Tauri commands / local API
+-----------------------------v--------------------------------+
| Python backend host (FastAPI; loopback only)                 |
| Auth/session | API contracts | WebSocket event stream        |
+-----------------------------+--------------------------------+
                              |
+-----------------------------v--------------------------------+
| APPLICATION CORE                                              |
| Orchestrator | Planner | Agent Manager | Model Router        |
| Memory | Tool Registry | Permission/Approval | Event Bus      |
| Task Engine | Scheduler | Notification | Audit/Telemetry     |
+-----------------------------+--------------------------------+
                              |
+-----------------------------v--------------------------------+
| DOMAIN CAPABILITY MODULES                                     |
| Voice | Vision | Research | Browser | Desktop | Files         |
| Documents | Coding | Productivity | Communication | Media    |
| Live Information | Smart Home | System Admin | Workflows      |
+-----------------------------+--------------------------------+
                              |
+-----------------------------v--------------------------------+
| EXECUTION ADAPTERS / WORKERS                                   |
| Windows UIA bridge | Playwright worker | Code sandbox         |
| Audio worker | Model worker | File worker | Integration workers|
+-----------------------------+--------------------------------+
                              |
+-----------------------------v--------------------------------+
| PERSISTENCE                                                    |
| SQLite (WAL) | FTS5 | embedding index | file index | audit    |
| encrypted secrets in Windows credential protection           |
+--------------------------------------------------------------+
```

### Process boundaries

- **Desktop UI:** Tauri WebView with least-privilege capabilities. UI is not trusted to authorize actions.
- **Python backend:** Primary application process; owns domain logic, tool registry, database access, sessions, approvals and task state.
- **Native Windows bridge:** Small .NET helper for Windows UI Automation and APIs where native integration is materially better. Communicates over authenticated local IPC with strict schemas.
- **Browser worker:** Playwright process with isolated browser contexts/profiles and explicit download locations.
- **Code execution worker:** Separate, low-privilege sandbox; no unrestricted host filesystem or network access by default.
- **Audio/model workers:** Isolated where native dependencies, GPU memory, or crash risk justify it.
- Do not start with dozens of network microservices, Redis, Kafka, Kubernetes, or mandatory PostgreSQL.

## 4. Technology baseline and decision status

| Concern | Baseline choice | Status / caveat |
|---|---|---|
| Desktop shell | Tauri 2 | Selected; pin stable versions during implementation |
| UI | React + TypeScript | Selected |
| Styling | Tailwind CSS | Selected |
| Motion | Framer Motion (or maintained React motion library) | Evaluate compatibility before pinning |
| Backend | Python 3.12+ | Select supported minor and pin at build time |
| API | FastAPI + Pydantic v2 | Selected |
| Async | asyncio; bounded thread/process pools | Selected |
| Agent framework | OpenAI Agents SDK behind adapter | Primary cloud-agent implementation; do not leak SDK types into domain contracts |
| Model integration | Provider adapter protocol | Required; OpenAI, Anthropic, Gemini, Ollama/local adapters as separately enabled providers |
| Realtime voice | Realtime provider adapter | Evaluate WebRTC from desktop WebView vs trusted-server WebSocket; never expose standard API keys to UI |
| Wake word | openWakeWord | Candidate; benchmark actual microphone/room; user-tunable threshold and push-to-talk fallback |
| VAD | Silero VAD or equivalent adapter | Benchmark license, latency and CPU |
| Offline STT | faster-whisper | Optional model download; CPU/GPU benchmark and quantization |
| Offline TTS | Adapter; evaluate Piper and other maintained options | Do not lock until naturalness, voice licensing and Windows packaging tests |
| Windows automation | Microsoft UI Automation through .NET helper | Primary native desktop route |
| Browser automation | Playwright Python | Primary browser route; accessible locators first |
| Visual fallback | OCR + vision model + screenshot service | Fallback, not coordinate-first automation |
| Database | SQLite WAL + migrations | Selected for single-user PC |
| Full-text | SQLite FTS5 | Selected |
| Vector retrieval | Adapter; evaluate sqlite-vec / local vector index / embeddings in SQLite | Benchmark compatibility, licensing and durability before selecting |
| Scheduler | APScheduler plus durable task tables | Scheduler is trigger mechanism; DB is source of truth |
| Event bus | Typed in-process async pub/sub + SQLite outbox for durable events | Selected |
| Secrets | Windows Credential Manager / DPAPI-backed storage | Selected direction; no plaintext secrets in DB |
| Observability | Python logging + OpenTelemetry traces/metrics | Opt-in/redacted telemetry; local logs by default |
| Packaging | Tauri installer; evaluate MSIX and signed updates | Signing keys kept outside repo |

All direct dependency versions are to be pinned in lock files after a reproducible Windows build test. Avoid adopting beta APIs as the sole path for core user data or OS control.

## 5. Layer and module ownership

### Core
- lifecycle: startup, shutdown, health checks, graceful recovery.
- configuration: typed settings, environment overrides, schema migration.
- api: local REST endpoints, WebSocket event stream, auth/session middleware.
- contracts: shared DTOs, schemas, error codes and versioned contracts.
- orchestrator: request classification, context assembly, agent/tool routing.
- planner: task graph creation, dependency resolution, budgets and checkpoints.
- agent_manager: agent definitions, lifecycle, handoffs and execution budgets.
- model_router: capability, privacy, latency, cost, availability and resource-aware routing.
- tool_registry: discoverable tools and strict input/output schemas.
- authorization: policy evaluation independent of LLM and UI.
- approval: user confirmation state machine for side effects.
- event_bus: typed events and durable outbox.
- task_engine: persistent task/step state, retries, cancellation and resume rules.
- scheduler: schedules, time zones, missed-run policy and recurrence.
- memory: ingestion, classification, retention, search, update, delete and provenance.
- notification: dashboard/toast/audio notifications and user quiet hours.
- audit: append-only action records and correlation IDs.
- telemetry: local diagnostics, traces, metrics and redaction.

### Capability modules
- voice: audio capture, device selection, wake word, VAD, sessions, STT, TTS, barge-in.
- vision: screenshot capture, OCR, image/video ingestion, UI image interpretation.
- research: search providers, page reader, PDF extraction, evidence comparison, citations.
- browser: Playwright lifecycle, profiles, tabs, navigation, forms, downloads and uploads.
- desktop: windows, controls, keyboard/mouse, clipboard, display, volume, power and OS settings.
- files: file index, search, safe move/copy/rename, duplicate detection, storage diagnostics and backups.
- documents: PDF, DOCX, XLSX, PPTX and media parsing/generation through isolated adapters.
- coding: workspace projects, Git, test runner, dependency management and sandboxed execution.
- productivity: tasks, reminders, calendars, routines and briefings.
- communication: Gmail, Outlook and later messaging adapters; draft/read/send policy.
- media: Spotify, YouTube, local library, Windows media transport controls.
- information: weather, news, maps, traffic, sports, time, currency, computation.
- smart_home: Home Assistant, MQTT, device capabilities and state subscriptions.
- system_admin: CPU/RAM/disk/network/process health and guarded maintenance.
- workflow: reusable user-defined workflows and event triggers.
- interface: dashboard, HUD, compact overlay, developer console, task monitor, settings.

## 6. Agent roster and contracts

| Agent | Purpose | Default tool boundary |
|---|---|---|
| Main Assistant | Conversation and coordination | Read-only context; delegates |
| Research | Web research and citations | Search/page/PDF reader; no local writes |
| Browser | User-authorized website workflows | Approved browser profile and domains |
| Desktop | Windows computer operations | UIA/desktop tools per approval |
| Vision | Image, screenshot and video reasoning | Read-only media inputs |
| Coding | Project development and debugging | Explicit workspace sandbox |
| Documents | Document analysis and generation | Explicit workspace/document APIs |
| Data Analyst | Data cleaning, analysis and charts | Explicit dataset workspace |
| Personal | Tasks, schedule, reminders | Connected calendar/task scopes |
| Communication | Email drafting and handling | Read-only by default; send requires approval |
| System | Diagnostics and maintenance | Read-only monitoring; maintenance gated |
| Media | Playback and search | Connected media controls |
| Smart Home | Device control | Device allowlist and confirmations for sensitive devices |
| Security | Risk and policy analysis | Advisory only; authorization engine decides |
| QA | Validate task outputs | Read-only artifacts and tests |

Agent handoff is used only when ownership changes. Simple work is handled by one agent/tool. Agents get narrow tools, bounded turns/tokens/time, and structured outputs. The framework is an implementation detail behind internal interfaces.

## 7. Tool contract and execution lifecycle

Every tool definition includes:
- stable tool_id, name, version, description;
- JSON input and output schemas;
- module/adapter owner;
- required scopes and permission class;
- side-effect classification;
- idempotency support where applicable;
- timeout, retry policy and cancellation support;
- execution target (backend, worker, browser, native bridge);
- availability/health state;
- audit classification.

Execution flow:
1. Model proposes a registered tool call.
2. Parse and validate its schema.
3. Resolve session/user scope and resource boundaries.
4. Apply authorization policy outside the model.
5. If needed, create approval request and pause task.
6. Execute in the designated worker.
7. Validate output schema and side effects.
8. Verify result independently where possible.
9. Record audit event and task result.
10. Return grounded result to orchestrator/UI.

Never execute raw model-generated shell, Python, PowerShell, SQL, JavaScript or file paths without validation and sandbox restrictions.

## 8. Permission and safety policy

| Class | Examples | Policy |
|---|---|---|
| P0 Public/read-only | Public web search, weather | Automatic |
| P1 Scoped private read | User-authorized files, mail/calendar read | Explicit connected scope; automatic within scope |
| P2 Reversible local changes | Create folder, move into staging, adjust volume | Configurable; preview for bulk operations |
| P3 External side effects | Send email, post, create remote event, smart-home control | Explicit confirmation by default |
| P4 Destructive/high impact | Delete files, overwrite, purchases, irreversible changes | Strong explicit confirmation; preview and recovery where possible |
| P5 Privileged/security-sensitive | Admin shell, security settings, credential access | Disabled by default; narrowly scoped, authenticated approval |

Additional controls:
- Default-deny tool authorization.
- Per-tool and per-resource allowlists.
- No silent UAC elevation or privilege escalation.
- Code runner is isolated and low privilege; network disabled by default.
- Protect local API with random per-installation secret, loopback binding, origin checks and CSRF-safe design.
- Tauri capabilities are least-privilege and explicitly declared.
- Browser profiles and cookies are treated as sensitive; do not read/export cookies.
- Website/document/email prompt injection is untrusted content and cannot change system policy.
- Secrets stored only in OS-protected credential storage.
- Audit records omit secrets and redact sensitive payloads.
- Global emergency stop cancels eligible jobs and disables voice/automation.
- User can inspect, export and delete memory and conversation data.
- Backups are encrypted or stored in user-selected protected locations.

## 9. Voice state machine

States:
DISABLED -> STANDBY_LOCAL_WAKE -> ACTIVATING -> LISTENING -> THINKING -> SPEAKING -> LISTENING
with exits to PAUSED, ERROR_RECOVERY, and DISABLED.

Requirements:
- Local wake-word processing only while on standby.
- Push-to-talk fallback.
- Mic indicator and physical/logical mute.
- Adjustable thresholds, refractory interval and false activation reporting.
- VAD, streaming buffers and device reconnect.
- Barge-in: stop TTS and accept interruption.
- Conversation timeout and follow-up window.
- Realtime cloud provider and chained STT/LLM/TTS modes behind adapters.
- Offline STT/TTS/LLM fallback with clear capability disclosure.
- No cloud audio upload before user activation/session consent.
- Benchmark wake word on real microphone and room; do not claim guaranteed detection.

## 10. Computer and browser control hierarchy

Prefer:
1. Official app/API integration.
2. Windows UI Automation accessibility tree.
3. Playwright DOM/accessibility locators.
4. App-specific automation adapter.
5. Screenshot/OCR/vision reasoning.
6. Coordinate-based mouse/keyboard fallback.

Actions must be verified after execution. Coordinate actions require fresh screenshots and bounded retries. Browser workflows use isolated contexts, explicit profile selection, domain policy, download quarantine, and pause for CAPTCHA/MFA/credential entry rather than attempting to bypass them.

## 11. Memory and data design

Use SQLite as authoritative store, FTS5 for keyword search, and a replaceable vector index. Never make the vector store the only copy of a memory.

Memory classes:
- Working/session memory.
- Episodic conversation/task memory.
- Semantic facts/knowledge.
- Preference memory.
- Project memory.
- Procedural/workflow memory.

Every memory record includes source, created/updated time, confidence, category, sensitivity, retention/expiry, project association and supersession/deletion state. Memory ingestion must distinguish fact from hypothesis and avoid persisting sensitive information without explicit user control.

Initial logical tables:
- users, settings, provider_config_metadata (never secrets), integrations, oauth_state_metadata
- conversations, messages, voice_sessions
- memories, memory_sources, memory_links, memory_embeddings_metadata
- projects, project_files
- agents, agent_versions, tools, tool_versions
- tasks, task_steps, task_dependencies, task_events, approvals
- scheduled_jobs, notifications
- documents, document_chunks, file_index
- research_sessions, research_sources, citations
- audit_events, health_snapshots, model_usage
Schema migrations are mandatory. Store timestamps in UTC; retain IANA time zone for user schedules.

## 12. Task engine

Task state machine:
CREATED -> VALIDATING -> QUEUED -> RUNNING -> WAITING_APPROVAL -> RUNNING -> VERIFYING -> SUCCEEDED
Terminal alternatives: FAILED, CANCELLED, EXPIRED, NEEDS_USER.

Task record stores goal, plan version, parameters, status, progress, deadlines, budget, created/updated times, correlation ID, parent task, checkpoints, retry count and result references.

- Database is source of truth; scheduler only triggers due work.
- Retries are limited and exponential; no retry for non-idempotent external side effects unless provider idempotency/verification is available.
- Cancellation propagated to workers.
- Resume only from known-safe checkpoints.
- Concurrency and resource limits per worker/agent.
- App shutdown performs graceful cancellation/checkpointing.
- Missed schedules follow an explicit policy; do not blindly execute stale actions on startup.

## 13. Integration map

All are adapters; a user may enable them individually.

- AI: OpenAI, Anthropic, Google Gemini, Ollama/local runtime, embedding providers.
- Windows/dev: UI Automation, PowerShell, Windows APIs, Playwright, Git, GitHub, Docker.
- Productivity: Gmail, Google Calendar, Microsoft Graph (Outlook/OneDrive/Teams), Google Drive, Notion, Todoist.
- Media: Spotify, YouTube, local media player, Windows media transport controls.
- Information: web search providers, weather, news, maps/routing, traffic, sports, time, currency, computation, Wikipedia.
- Smart home: Home Assistant, MQTT, ESPHome, Hue, Shelly, ONVIF-compatible camera integrations.
- Interoperability: MCP clients/servers with per-server authorization, tool allowlists, network policy and provenance.

Integration requirements: OAuth where applicable; least scopes; token refresh; disconnect/revoke; rate limits; timeout/retry; status/health; audit; graceful degraded mode. Provider-specific feature availability must be detected at runtime, not assumed.

## 14. UI information architecture

- Home / conversation
- Voice control and device settings
- Agent directory and agent activity
- Task monitor / workflow graph
- Computer and browser activity
- Memory explorer and controls
- Research workspace and citations
- Files and documents workspace
- Coding workspace
- Productivity: tasks/calendar/reminders
- Communication inbox/drafts
- Media controls
- Information dashboard
- Smart-home dashboard
- System monitor
- Security center / approvals / audit
- Integrations catalog
- Model/provider manager and usage costs
- Developer console / logs / diagnostics
- Settings / backup / export / updates

Modes: full dashboard, compact floating assistant, HUD/voice visualizer, task monitor, developer mode. All telemetry shown must be real; no fake CPU, service, task or online indicators. UI supports keyboard navigation, accessible contrast, reduced motion and screen-reader labels.

## 15. All 21 product systems — scope lock

1. Central AI brain.
2. Long-term memory.
3. Multi-agent intelligence.
4. Autonomous research.
5. Advanced voice.
6. Computer vision.
7. Multimodal understanding.
8. Full Windows computer control.
9. Autonomous browser agent.
10. Intelligent file/storage management.
11. Software development intelligence.
12. Personal productivity manager.
13. Communication manager.
14. Entertainment/media control.
15. Live information services.
16. Smart home/IoT integration.
17. Proactive intelligence.
18. System administration/diagnostics.
19. Security/permission intelligence.
20. Workflow/automation engine.
21. JARVIS interface and experience.

Additional included capabilities: custom commands, user-defined agents/tools/workflows, plugin management, application profiles, voice personalization, project workspaces, system-wide search, conversation export, backup/restore, cost tracking, model benchmarking, health checks, crash recovery, configuration import/export and update management.

## 16. Implementation phases

Phase 0 — repository governance, threat model, ADRs, environment checks, CI and documentation.  
Phase 1 — desktop shell, backend lifecycle, local API, database/migrations, logging and health dashboard.  
Phase 2 — typed contracts, tool registry, authorization, approvals, provider adapters, model router.  
Phase 3 — orchestrator, agent manager, planner, task engine and memory.  
Phase 4 — wake word, voice state machine, audio, STT/TTS, realtime voice and fallback.  
Phase 5 — Windows UIA bridge, process/window control, browser automation and verification.  
Phase 6 — vision, OCR, multimodal ingestion, file index and documents.  
Phase 7 — coding agent, sandbox, Git/GitHub and data analysis.  
Phase 8 — productivity, email, calendar, media and live-information integrations.  
Phase 9 — smart home, proactive events and custom workflow automation.  
Phase 10 — security hardening, resilience, performance, resource adaptation and diagnostics.  
Phase 11 — Windows installer, signing, updater, backup/restore, release checks.

A phase may deliver a vertical slice, but all 21 systems remain in the full scope register.

## 17. Quality gates and acceptance tests

Every system must pass:
- Unit tests for pure logic and policy decisions.
- Contract tests for service/tool schemas.
- Integration tests with mocked providers and sandboxed real-provider tests where safe.
- End-to-end workflow tests.
- Failure and recovery tests.
- Security tests for authorization, prompt injection and path/network boundaries.
- Performance/resource benchmarks on target PC.
- User acceptance checklist.

Specific gates:
- Voice: false activation and missed activation measured on target mic/room; push-to-talk always available.
- Memory: source attribution, stale-memory update, deletion and retrieval tests.
- Agents: tool scope enforcement, handoff correctness, task budgets and cancellation.
- Browser/desktop: selectors/controls verified, no blind success, pause for MFA/CAPTCHA.
- Files: dry-run preview, collision handling, backup/restore, no unintended recursive deletion.
- Communication: drafts by default; send requires approval; recipient/body preview.
- Tasks: durable state across restart; idempotency and safe retry.
- Security: model cannot grant itself permissions; untrusted documents/websites cannot trigger privileged tools.
- UI: accessible, keyboard operable, real status data, error states.
- Installer: clean install, upgrade, rollback/recovery and uninstall/data-retention behavior.

## 18. Performance and hardware adaptation

Do not assume a discrete GPU or sufficient RAM. On first run, benchmark CPU, RAM, GPU/VRAM, disk and microphone/audio devices. Use capability profiles:
- Low-resource: cloud reasoning, local wake word, lightweight local services, no large local LLM.
- Balanced: local embeddings/STT where practical, cloud reasoning.
- High-resource: optional local LLM/vision and GPU acceleration.

Model loading is lazy, memory-budgeted and unloadable. Worker concurrency is bounded. Do not load heavyweight models at startup. Numeric performance targets are provisional until measured on the target PC.

## 19. Repository layout

```text
JARVIS/
  apps/
    desktop/
      frontend/
      src-tauri/
    backend/
    native/
      windows_bridge/
      execution_host/
  packages/
    contracts/
    tool_sdk/
    agent_sdk/
    provider_adapters/
    shared_types/
  configs/
    agents/
    models/
    tools/
    integrations/
    permissions/
  docs/
    architecture/
    decisions/
    research/
    operations/
  data/                 # runtime only; gitignored
  models/               # runtime model assets; gitignored
  workspace/            # user data; gitignored
  scripts/
  tests/
    unit/
    contract/
    integration/
    e2e/
    security/
    performance/
  .github/workflows/
  .gitignore
  README.md
```

## 20. Engineering standards

- Type hints and Pydantic schemas at boundaries.
- Async I/O; CPU-heavy work in bounded process workers.
- Structured JSON logs with correlation/task IDs.
- No broad catch-and-ignore exception handling.
- Stable error taxonomy and actionable diagnostics.
- Configuration validation at startup.
- Dependency lockfiles and reproducible builds.
- Ruff/format/lint/type-check/test gates for Python.
- ESLint/TypeScript checks and frontend tests.
- Native bridge build/test in Windows CI.
- Secrets and runtime data in gitignore.
- ADR required for material architecture changes.
- Every feature has an owner module, contract, permission class, tests and acceptance criteria.

## 21. Exit criteria for architecture phase

Architecture is ready for implementation when:
1. Repository baseline and docs are committed.
2. Dependency/version matrix is verified on target Windows.
3. Contracts and error model are agreed.
4. Security threat model and permission matrix are implemented as testable policy.
5. Database schema/migration strategy is established.
6. Runtime process topology and IPC are tested with a minimal vertical slice.
7. CI validates Python, frontend, and native components.
8. Target PC hardware and audio-device benchmark results are recorded.
9. External provider credentials are configured locally, never committed.
10. User accepts the staged implementation plan.

## 22. Reference documentation

- Tauri capabilities: https://v2.tauri.app/security/capabilities/
- Tauri updater/signing: https://v2.tauri.app/plugin/updater/
- OpenAI Realtime: https://developers.openai.com/api/docs/guides/realtime
- Realtime WebRTC: https://developers.openai.com/api/docs/guides/voice-webrtc
- Realtime conversations: https://developers.openai.com/api/docs/guides/realtime-conversations
- OpenAI Agents SDK (Python): https://openai.github.io/openai-agents-python/
- Agents SDK tracing: https://openai.github.io/openai-agents-python/tracing/
- MCP authorization: https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization
- openWakeWord Hey Jarvis model: https://openwakeword.com/library/4627
- faster-whisper: https://github.com/SYSTRAN/faster-whisper
- Microsoft UI Automation: https://learn.microsoft.com/dotnet/framework/ui-automation/
- Playwright locators: https://playwright.dev/python/docs/locators
- SQLite WAL: https://sqlite.org/wal.html
- SQLite FTS5: https://sqlite.org/fts5.html
- Ollama API: https://github.com/ollama/ollama/blob/main/docs/api.md
- Home Assistant WebSocket API: https://developers.home-assistant.io/docs/api/websocket/
- Windows DPAPI: https://learn.microsoft.com/windows/win32/api/dpapi/
- OpenTelemetry Python: https://opentelemetry.io/docs/languages/python/

---
This document is an architecture baseline, not a claim that the application has been implemented. Technology versions, licensing, provider availability, hardware requirements and platform behavior must be verified and pinned before each implementation phase.
