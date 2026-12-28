# JARVIS Implementation Roadmap

All 21 systems are retained in product scope. Phases are a dependency-aware delivery order, not a feature cut.

## Phase 0 — Architecture and repository foundation

Deliver:
- Architecture, threat model, feature register and service registry.
- ADR process and engineering standards.
- Repository layout and safe ignore rules.
- CI skeleton and required status checks.
- Target PC hardware/audio inventory.
- Version and licensing research.

Exit: baseline docs committed; no secrets/runtime artifacts tracked; build strategy agreed.

## Phase 1 — Desktop and backend vertical slice

Deliver:
- Tauri 2 + React/TypeScript shell.
- Python FastAPI backend host.
- Authenticated loopback IPC/API.
- Health endpoint and real service status.
- SQLite connection, migrations and backup basics.
- Typed error model, structured logs and correlation IDs.

Exit: clean Windows build starts UI and backend, reports real health, shuts down gracefully.

## Phase 2 — Contracts, tools and security

Deliver:
- Versioned Pydantic request/response contracts.
- Tool registry and adapter interface.
- Default-deny authorization engine.
- Approval manager and audit log.
- OS credential storage interface.
- Provider adapter contracts.

Exit: test tool allowed, denied and approval-required paths independent of any LLM.

## Phase 3 — Intelligence, agents, memory and tasks

Deliver:
- Model router and provider adapters.
- Orchestrator and conversation manager.
- Agent manager and specialist agent definitions.
- Planner/task graph.
- Persistent task state, cancellation and recovery.
- Structured, full-text and semantic memory adapters.

Exit: multi-step task through registered mock tools, recover after restart, memory can be inspected and deleted.

## Phase 4 — Voice

Implemented foundation:
- Authenticated push-to-talk audio upload endpoint with file type and size limits.
- Lazy local faster-whisper transcription service, CPU/int8 execution and model cache.
- Desktop microphone recording with echo cancellation, noise suppression and explicit stop control.
- System-installed WebView speech synthesis for assistant responses.
- Voice runtime status and failure states; no model download until the first transcription.

Remaining:
- Device selection and recovery.
- Voice activity detection and local wake-word worker.
- Realtime provider adapter, barge-in/interruption and conversation state.
- Persistent microphone privacy indicator and Windows hardware testing.
- Latency, transcription quality and resource benchmarks on supported PCs.

Exit: wake, listen, respond, interrupt, mute, recover device; benchmark room-specific false activations. Current push-to-talk foundation is in development, not voice-system acceptance.

## Phase 5 — Windows and browser automation

Deliver:
- Native UI Automation helper.
- Process/window/service controls.
- Browser worker with Playwright.
- Screenshot/OCR fallback.
- Desktop and browser activity display.
- Action verification and safe approvals.

Exit: tested multi-step desktop/browser flow; no blind success claims; permission gates enforced.

## Phase 6 — Vision, documents and files

Deliver:
- Image, screenshot and video inputs.
- OCR and multimodal understanding.
- File index and natural-language file search.
- PDF/DOCX/XLSX/PPTX processing adapters.
- Safe file operations and recovery.
- Document workspace.

Exit: representative file formats work with size limits, validation and safe errors.

## Phase 7 — Coding and data analysis

Deliver:
- Workspace-scoped coding agent.
- Low-privilege execution sandbox.
- Git/GitHub adapters.
- Dependency and test runner.
- Data analysis agent and visualization workflows.
- Diff review and approval for modifications.

Exit: coding task can edit isolated workspace, run tests, show diff and avoid host escape.

## Phase 8 — Personal and external services

Deliver:
- Calendar and task integrations.
- Gmail/Outlook read and draft workflows.
- Send-after-approval.
- Spotify, YouTube and local media.
- News, weather, maps, routes, sports, time and currency adapters.
- Cost/usage tracking.

Exit: each integration independently connectable/disconnectable, scoped, diagnosed and tested.

## Phase 9 — Smart home and proactive workflows

Deliver:
- Home Assistant and MQTT adapters.
- Device registry, state and capabilities.
- Sensitive-device approvals.
- Event triggers, custom workflows and quiet hours.
- Proactive briefings and selected monitoring.

Exit: user can inspect/disable every proactive rule and device action.

## Phase 10 — Resilience and production quality

Deliver:
- Resource-aware model loading.
- Rate limits and concurrency budgets.
- Observability and diagnostics.
- Crash recovery, backup/restore, migration tests.
- Security penetration tests for defined threat scenarios.
- Accessibility and UX polish.

Exit: acceptance register evidence for every implemented feature; no critical security findings.

## Phase 11 — Windows distribution

Deliver:
- Reproducible Windows packaging.
- Installer, upgrade, uninstall and data retention behavior.
- Signed update mechanism.
- Model download manager.
- First-run setup and diagnostics.
- Release notes and rollback/recovery procedure.

Exit: clean install/upgrade/uninstall tested on supported Windows environments.

## Work tracking

For each feature, create a task/issue with:
- Owner module.
- Interface contract.
- Dependency list.
- Permission class.
- Failure behavior.
- Test plan.
- Acceptance evidence.
- Documentation update.

Do not mark a phase complete merely because code compiles.

Current implementation update (2026-12-28): the current vertical slice includes provider-backed multi-turn chat; SQLite conversations with resume, auto-titles and deletion; local full-text memories with create, search, edit and delete; bounded model-reasoning specialist orchestration with persisted steps; persistent tasks with restart recovery, atomic claims, and authenticated user cancellation; authenticated read-only workspace file listing/search/preview; provider-key save/remove through the OS credential vault; single-use approvals and redacted audit events; private API session enforcement; and a React/Tauri desktop console. The voice foundation now includes a local faster-whisper transcription service, bounded authenticated audio uploads, push-to-talk recording UI and system-voice playback. The native layer contains Windows Credential Manager commands and a development backend process manager with log capture; Windows native compilation is still under verification after adding a generated fallback icon. Continuous wake-word, interruption/barge-in, browser automation, vision, native UI automation, external integrations, production packaging and full acceptance evidence remain outstanding. These are active foundation capabilities, not completed end-to-end versions of the 21 systems.
