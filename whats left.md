# whats left

JARVIS project-completion tracker. Last reviewed: 2026-12-28.
Target: Windows-first personal AI desktop assistant; all 21 systems remain in scope.

## Rules for this tracker
- This file is the single list of unfinished project work.
- A task leaves **Outstanding work** only after implementation, tests, documentation and relevant real-Windows acceptance evidence pass.
- Move completed tasks to **Completed work log** with a date and evidence reference. Partial work stays outstanding.
- A system is not complete just because code compiles, a UI exists, or a mock passes.
- The project is complete only when all 21 systems and all final release gates are verified.

## Current checkpoint
- Active integration branch: `feat/part-3-integrations`; head: `a3751094ce94aad90d0b551f38f8ffea8424b794`.
- Stacked draft PRs: Part 1/2 secure browser foundation [PR #1](https://github.com/siddharth-dahiya-1234/JARVIS/pull/1); Part 3 integrations and Windows bundle [PR #2](https://github.com/siddharth-dahiya-1234/JARVIS/pull/2), based on `feat/secure-browser-fetch`.
- Exact-head CI on `a3751094` completed successfully: Backend CI, Desktop Frontend CI, Native Desktop CI, Security and Supply Chain, and Windows Release Bundle. Runs: [Backend](https://github.com/siddharth-dahiya-1234/JARVIS/actions/runs/52314569372), [Frontend](https://github.com/siddharth-dahiya-1234/JARVIS/actions/runs/52314569435), [Native](https://github.com/siddharth-dahiya-1234/JARVIS/actions/runs/52314569367), [Security](https://github.com/siddharth-dahiya-1234/JARVIS/actions/runs/52314569348), [Windows bundle](https://github.com/siddharth-dahiya-1234/JARVIS/actions/runs/52314569410).
- Windows Release Bundle on this exact head completed successfully, including packaged backend health smoke test, NSIS installer compilation and artifact upload. This is CI packaging evidence only; clean-machine install/upgrade/uninstall and target-PC acceptance remain outstanding.
- The latest successful Windows bundle supersedes the earlier pending checkpoint. Do not treat earlier cancelled workflow runs on superseded commits as failures of the current head.
- Feature-first implementation remains active. Keep the 21-system acceptance register authoritative; do not mark a system Verified without integration tests and relevant real-Windows/provider acceptance evidence.
- Three committed lockfiles exist: `apps/backend/uv.lock`, `apps/desktop/frontend/package-lock.json` and `apps/desktop/src-tauri/Cargo.lock`. Python lock resolution is scoped to the supported Windows platform.
- Complete generated OpenAPI TypeScript declarations are committed at `apps/desktop/frontend/src/openapi.generated.d.ts`.
- Repository branch protection, target-PC hardware inventory, manual screen-reader testing, external provider OAuth/device consent, installer lifecycle tests, signing, checksums and SBOM remain owner/device/release acceptance dependencies.

## Existing foundations (present; not full system acceptance)
These are already represented in the codebase. They are foundations, not claims that the corresponding system is complete:
- Tauri 2 + React/TypeScript desktop shell and FastAPI backend, with pinned Windows-first toolchain baseline (see `docs/architecture/PLATFORM_SUPPORT.md`).
- OpenAI, Anthropic, Google Gemini and Ollama provider adapters.
- Provider-backed chat and persistent conversations with history/resume, titles and deletion.
- SQLite local memories with create/search/edit/delete foundation and per-request memory context opt-in.
- Bounded planner/specialist orchestration and persisted task steps.
- Persistent tasks, atomic claims, restart recovery and user cancellation foundation.
- Local-session protection for private API routes.
- Tool registry, default-deny authorization foundation, one-time argument-bound approvals and redacted audit events.
- OS credential-vault adapter and provider credential management.
- Read-only workspace file listing, search and text preview.
- Push-to-talk audio upload, optional faster-whisper transcription and system voice playback.
- Native Credential Manager bridge and development backend process/log lifecycle.
- DNS-pinned public HTTPS research fetch foundation with TLS hostname verification, redirect/size/time limits, HTML extraction and source URL propagation.
- Desktop security console, memory manager, voice controls, task view, research panel and workspace storage-analysis panel foundations.
- Versioned API/tool manifest, shared TypeScript health/event/settings/diagnostics contracts, generated full OpenAPI TypeScript declarations, and authenticated durable task event stream.
- Transactional SQLite schema migration registry, validated secret-safe settings import/export, explicit health reason codes, redacted structured logs, correlation IDs, bounded request/worker traces, metrics and sanitized diagnostics.
- Committed Python/npm/Cargo lockfiles and Windows-targeted locked CI workflows.
- CPU/memory/disk and optional NVIDIA GPU telemetry, resource admission gates, provider/network rate caps and bounded queues; see `docs/architecture/RESOURCE_BUDGETS.md`.
- Playwright keyboard and axe-core WCAG automated accessibility checks; manual screen-reader acceptance remains open.

## Outstanding work

### 0. Foundation and engineering
- [x] Pin supported Windows client baseline (Windows 11 25H2 build 26200+, x64), exact Python 3.14.11, Node 26.15.1, Rust 1.101.0 and .NET SDK 10.0.405; document WebView2 Evergreen auto-servicing policy.
- [ ] Inventory target PC CPU, RAM, GPU/VRAM, storage and audio hardware; define supported hardware tiers. **Provisional tiers and a sanitized PowerShell collector exist; the target PC report has not been collected or benchmarked.**
- [ ] Review and pin production dependencies, versions, licenses, Windows support and security advisories; maintain committed lockfiles. **Committed `uv.lock`, `package-lock.json` and `Cargo.lock`; Python resolution is scoped to win32 and CI uses locked installs. Exact-head audits and complete optional-dependency/Windows qualification still need CI approval and review.**
- [ ] Add secret/dependency/license scanning and artifact checks to CI. **Gitleaks and artifact scans passed on the latest head; locked Python/npm audits and the separate Linux RustSec/license job are running on that head.**
- [ ] Protect release/main branches and enforce required CI checks. **Instructions are documented in `docs/BRANCH_PROTECTION.md`; GitHub administrator access was unavailable, so actual protection is unverified.**
- [x] Finish versioned API/tool contracts and shared/generated frontend types. **Version manifest, tool contract versions, shared TypeScript types, OpenAPI export script and committed full generated declarations cover the complete OpenAPI surface.**
- [x] Add versioned database migrations, schema compatibility checks and migration tests.
- [x] Finish typed configuration, validation, import/export and safe defaults for the exposed runtime settings; exports exclude secrets.
- [x] Implement truthful service registry/health reasons for all 21 roadmap systems, including explicit NOT_CONFIGURED states.
- [ ] Complete structured logs, correlation IDs, redaction, traces, metrics and privacy-safe diagnostic export. **JSON logs redact sensitive fields and inline credentials; request/correlation IDs propagate; bounded HTTP and background-worker spans, route metrics and sanitized diagnostics are implemented. Orchestrator/agent/provider child spans, cross-process distributed tracing and OTLP export remain outstanding.**
- [x] Implement authenticated WebSocket task events and durable SQLite outbox with bounded first-frame auth and at-least-once delivery.
- [ ] Add global CPU/RAM/GPU/disk/network/provider budgets, bounded queues and backpressure. **CPU, process/system memory, disk and optional NVIDIA VRAM telemetry now feed admission gates for chat, provider tests, tasks and voice; provider and public-research sliding-window rate limits plus existing concurrency/queue/outbox/hash caps are implemented. OS-level CPU quotas, per-worker memory/VRAM reservations, non-NVIDIA GPU telemetry and rate limits for future network adapters remain outstanding.**
- [ ] Complete accessibility, keyboard navigation, screen-reader, high-contrast and reduced-motion support. **Keyboard skip-link smoke test and axe-core WCAG A/AA browser audit passed on the latest frontend head after muted-text contrast fixes; focus, ARIA, high-contrast and reduced-motion baselines exist. Manual Windows Narrator/NVDA and real-device end-to-end acceptance remain outstanding.**

### Central AI brain — implementation checkpoint (2026-12-28)

Implementation foundations now on this branch include native provider SSE streaming and desktop Stop/interruption; multi-turn persistence and summary compaction; deterministic intent classification; typed bounded dependency plans; provider health/capabilities and fallback; tool/output/postcondition guardrails; idempotency and retry/backoff; provenance-aware token budgets; evaluation coverage; and model usage diagnostics.

This work slice additionally enforces provider-specific context windows with output headroom, rejects latest user turns that do not fit, routes background tasks through the deterministic router and bounded orchestrator, and checks persisted planner step transitions using compare-and-set results.

Evidence: `apps/backend/jarvis/{brain,llm,app,orchestrator}.py`, `apps/backend/tests/{test_brain,test_model_router,test_api}.py`, `apps/desktop/frontend/src/App.tsx`, and `docs/architecture/CENTRAL_AI_BRAIN.md`.

**Still required before closing any checklist item:**
- Backend pytest, frontend typecheck/build, native Windows desktop and security/supply-chain workflows must pass on the exact final PR head.
- Real Windows validation of interruption/disconnect cleanup, cancellation/recovery and no partial turn persistence.
- A measured evaluation corpus with thresholds for routing, hallucination, prompt injection and multi-step task quality must run and have results recorded.
- Usage and any operator-configured price estimates must be checked against provider usage/billing reports; missing rates/usage must remain unavailable, not fabricated.
- Human acceptance must verify summary continuity, provider outage recovery, approval-gated tool execution and truthful task completion reporting.

### 1. Central AI brain
- [ ] Finish streaming multi-turn conversation, interruption, context management and summarization.
- [ ] Add intent classification and deterministic routing between chat, tools, agents and workflows.
- [ ] Finish typed bounded planning with dependencies, checkpoints, budgets and stop conditions.
- [ ] Add health-aware provider fallback and model capability registry.
- [ ] Validate model outputs/tool calls and verify postconditions before reporting success.
- [ ] Add provenance-aware context assembly and token budgets.
- [ ] Add safe retry/backoff and idempotency controls.
- [ ] Build evaluation suites for routing, hallucination, prompt injection and task quality.
- [ ] Show model usage, latency, tokens and estimated costs.
- [ ] Acceptance: multi-turn tasks use permitted capabilities, recover from provider errors and report only verified outcomes.

### Long-term memory — implementation checkpoint (2026-12-28)

Migration 3 and the memory service now provide structured types, project scope, provenance, confidence, sensitivity, expiry, status and supersession metadata; typed provenance-bearing relations; conflict candidates and explicit superseding corrections; hybrid FTS5 + rebuildable local vector retrieval; approval-gated ingestion; expiry cleanup; JSON export; source-derived deletion; and project/sensitivity-aware automatic retrieval. The desktop manager exposes metadata and export/delete-all controls.

Evidence: `apps/backend/jarvis/database.py`, `apps/backend/jarvis/models.py`, `apps/backend/jarvis/app.py`, `apps/backend/tests/test_database.py`, `apps/backend/tests/test_api.py`, `apps/desktop/frontend/src/MemoryManager.tsx`, and `docs/architecture/LONG_TERM_MEMORY.md`.

**Remaining acceptance gaps (do not mark the system complete yet):**
- The current 256-dimensional feature-hash encoder is a deterministic local vector baseline, not a transformer semantic embedding. Add a real local/provider embedding adapter and benchmark semantic relevance before calling semantic retrieval complete.
- Conversation ingestion reads actual stored messages. File/integration ingestion currently accepts explicitly approved bounded content with provenance; native workspace-file and connected-app adapters still need to be wired into this boundary.
- Add measured retention-policy controls and a Windows UI flow for inspecting/superseding relationship history; the API and database primitives exist.
- Run backend pytest, frontend typecheck/build, migration upgrade tests from a real v2 database, and exact-head Windows acceptance.
- Verify full deletion/export across backup/restore and all future derived indexes before release.

### 2. Long-term memory
- [ ] Add structured memory types, relationships, provenance, confidence, sensitivity and expiry.
- [ ] Add semantic/vector retrieval alongside FTS5 with rebuildable indexes.
- [ ] Add user-approved ingestion from conversations, files and integrations.
- [ ] Add conflict detection, correction, superseding facts and deduplication.
- [ ] Add retention controls, export and full deletion from source/derived indexes.
- [ ] Add project-scoped memory and privacy-safe retrieval.
- [ ] Test relevance, provenance, restart, index rebuild and deletion.
- [ ] Acceptance: user can inspect, correct, export and delete memory and derived records.

### 3. Multi-agent intelligence
- [ ] Add versioned agent lifecycle/configuration and enable/disable controls. Part 1 adds persisted enable/disable preferences, authenticated PATCH API, audit events and a desktop Agent Manager; versioned per-agent configuration and restart/Windows acceptance remain open.
- [ ] Give specialists narrow typed tools and scoped permissions; model-only reasoning is not full acceptance.
- [ ] Add dependency-aware task graphs, safe parallelism, handoffs and result contracts.
- [ ] Add per-agent budgets, timeouts, cancellation and worker isolation.
- [ ] Add safe checkpoints, resume and interrupted-step recovery.
- [ ] Add agent trace view with handoffs, tools, outputs, cost, timing and failures.
- [ ] Test prompt injection, permission escalation, conflicting results and untrusted agent output.
- [ ] Acceptance: specialists execute real permitted work, persist traceable steps and recover/cancel safely.

### 4. Autonomous research
- [x] Add configurable search-provider adapter, ranking, result timestamps and URL deduplication. **Brave Search API adapter added; requires user-configured `JARVIS_BRAVE_SEARCH_API_KEY`.**
- [x] Support research queries without requiring user-supplied URLs. **Desktop search UI now lists sources and routes selected URLs through the SSRF-resistant page reader.**
- [ ] Add safe PDF/document reading with page/section citations.
- [ ] Add source-quality evaluation, primary-source preference and date/freshness handling.
- [ ] Map claims to sources with verifiable locators and citation validation.
- [ ] Compare conflicting sources and report uncertainty.
- [ ] Harden HTML parsing against malformed/hostile input, encoding and resource exhaustion.
- [ ] Test DNS rebinding, mixed public/private DNS, IPv4/IPv6, redirect loops, TLS mismatch, proxy bypass, compressed/oversized bodies and timeouts.
- [ ] Persist research sessions and add a user-facing source/report viewer.
- [ ] Acceptance: user can ask a question and receive a current, balanced, verifiable cited report.

### 5. Advanced voice
- [ ] Add microphone/speaker enumeration, device selection, hot-plug and recovery.
- [ ] Add local VAD and bounded voice-session manager.
- [ ] Add local wake-word worker, sensitivity controls and false-trigger feedback.
- [ ] Add realtime provider adapter and streaming audio.
- [ ] Add barge-in that immediately interrupts TTS.
- [ ] Add persistent mic privacy indicator, hardware mute and clear standby/active states.
- [ ] Add audio/transcript retention and cloud-audio consent controls.
- [ ] Add reconnect/fallback and device-loss recovery.
- [ ] Benchmark latency, transcription quality, CPU/RAM and false activations on target hardware.
- [ ] Acceptance: wake, listen, respond, interrupt, mute and recover; no cloud audio before activation.

### 6. Computer vision
- [ ] Add bounded image/screenshot ingestion and OCR/layout extraction with confidence.
- [ ] Add scene/object understanding grounded to regions/coordinates.
- [ ] Add timestamped video frame sampling and summaries.
- [ ] Add visual action feedback and uncertainty fallback.
- [ ] Add camera/screenshot privacy and retention controls.
- [ ] Acceptance: representative images/screenshots/video are understood with grounded references and safe failure states.

### 7. Multimodal understanding
- [ ] Unify mixed text/audio/image/video/document inputs.
- [ ] Add modality adapters and capability-aware model routing.
- [ ] Preserve timestamps, page/frame locators and source provenance.
- [ ] Add cross-modal reasoning and source-grounded summaries.
- [ ] Add upload, decompression, malware-safe parsing and cancellation limits.
- [ ] Acceptance: mixed-modality tasks work end-to-end with traceable references.

### 8. Windows computer control
- [ ] Build dedicated .NET UI Automation helper with strict authenticated typed IPC.
- [ ] Add window/process discovery and safe focus management.
- [ ] Add UIA-first element discovery and actions.
- [ ] Add scoped keyboard/mouse/clipboard/display/volume controls.
- [ ] Add screenshot/OCR fallback with confidence checks.
- [ ] Add safe process/service controls; no arbitrary command pass-through or silent elevation.
- [ ] Add post-action verification, evidence and recovery.
- [ ] Add approvals for consequential actions.
- [ ] Test real Windows apps, DPI scaling, multiple monitors and permission boundaries.
- [ ] Acceptance: multi-step desktop tasks have verified postconditions and no unapproved privileged actions.

### 9. Browser agent
- [ ] Implement isolated Playwright worker and browser lifecycle.
- [ ] Add isolated profiles/contexts and explicit user login handoff; never extract cookies/passwords.
- [ ] Add DOM/accessibility-first navigation, tabs and page interaction.
- [ ] Add safe forms, uploads and downloads with preview/quarantine/type checks.
- [ ] Add domain/navigation policies and download-directory boundaries.
- [ ] Pause for MFA/CAPTCHA; do not bypass human verification.
- [ ] Defend against page/DOM/screenshot/download prompt injection.
- [ ] Add approval, action trace and post-action verification.
- [ ] Test session isolation, malicious pages, downloads, file access and browser crashes.
- [ ] Acceptance: real browser workflows run in isolation and pause for authentication/sensitive side effects.

### 10. Files and storage
- [ ] Add indexed catalogue for explicitly approved roots.
- [ ] Add safe content extraction/indexing for common file types.
- [ ] Add near-duplicate detection; exact duplicate detection is implemented with bounded SHA-256 hashing and remains read-only.
- [ ] Add copy/move/rename/organize with dry-run and preview.
- [ ] Add delete-to-trash/staging, undo and recovery.
- [ ] Add cleanup suggestions and reversible cleanup workflows; bounded read-only storage analysis is implemented.
- [ ] Test canonical paths, symlinks/reparse points, traversal and race conditions.
- [ ] Add index freshness and ignored-folder controls.
- [ ] Acceptance: approved roots can be searched/organized reversibly without escaping scope.

### 11. Software development intelligence
- [ ] Add project/workspace registration and repository boundaries.
- [ ] Add coding agent with codebase indexing and task planning.
- [ ] Add low-privilege execution sandbox with restricted filesystem/network/resources.
- [ ] Add dependency/license/security inspection and install policy.
- [ ] Add test/lint/build runners with output capture and cancellation.
- [ ] Add Git status/diff/branch/commit workflows with approval for writes/pushes.
- [ ] Add patch review, rollback and generated-code provenance.
- [ ] Test sandbox isolation and malicious dependency handling.
- [ ] Acceptance: coding tasks edit isolated workspaces, run tests, show diffs and remain sandboxed.

### 12. Personal productivity
- [ ] Add durable tasks/reminders, recurrence, priorities, deadlines and completion.
- [ ] Add calendar adapters and event search/create/update/delete.
- [ ] Support IANA time zones, DST, recurrence exceptions and missed-run policy.
- [ ] Add daily/weekly briefings and user-configurable prioritization.
- [ ] Add notifications, quiet hours, snooze and delivery preferences.
- [ ] Require approval for calendar changes/invitations.
- [ ] Acceptance: reminders/calendar operations survive restart and handle time zones correctly.

### 13. Communication manager
- [ ] Add scoped OAuth, connect/disconnect and token revocation.
- [ ] Add mailbox search, thread reading and safe attachment preview.
- [ ] Add draft creation/editing with recipient/content/attachment preview.
- [ ] Send only after explicit approval of exact recipients/content/attachments.
- [ ] Add reversible inbox organization and idempotent send verification.
- [ ] Add email/attachment retention and redaction controls.
- [ ] Acceptance: search/read/draft work and external sending always requires explicit approval.

### 14. Entertainment and media
- [ ] Add independent Spotify, YouTube and local media adapters.
- [ ] Add search, playback, pause/resume, queue, volume and device selection.
- [ ] Add scoped OAuth and connect/disconnect.
- [ ] Add privacy controls for history/recommendations.
- [ ] Handle unavailable/region-restricted content and provider outages.
- [ ] Acceptance: media works across supported providers without exposing credentials.

### 15. Live information
- [ ] Add weather, news, maps/routes, traffic, sports, time and currency adapters.
- [ ] Include source, timestamp, timezone and freshness in live results.
- [ ] Add location permission and location selection.
- [ ] Add route/map display and travel-mode preferences.
- [ ] Add attribution, stale-data handling, fallback and rate limits.
- [ ] Acceptance: live answers are sourced/timestamped and identify stale or unavailable data.

### 16. Smart home and IoT
- [ ] Add Home Assistant/MQTT adapters.
- [ ] Add device discovery, registry, capabilities, state subscriptions and health.
- [ ] Add device/capability allowlists.
- [ ] Require strong approval for locks, alarms, cameras and other sensitive devices.
- [ ] Verify commands against device state.
- [ ] Add network/auth/credential protections and disconnect controls.
- [ ] Acceptance: only allowed devices are controlled and sensitive actions are confirmed and verified.

### 17. Proactive intelligence
- [ ] Add user-defined time/event/task/service triggers.
- [ ] Add quiet hours, rate limits, notification priorities and anti-spam.
- [ ] Explain why each alert/suggestion was generated.
- [ ] Add per-rule pause/disable/edit/delete.
- [ ] Require approval for sensitive/high-impact actions.
- [ ] Add durable trigger state, deduplication and restart recovery.
- [ ] Acceptance: every proactive rule is inspectable and easy to disable.

### 18. System administration
- [ ] Add accurate CPU/RAM/disk/GPU/network/process telemetry.
- [ ] Add diagnostics for backend, DB, workers, providers, audio and native helper.
- [ ] Add safe maintenance recommendations with impact explanations.
- [ ] Add cleanup actions with dry-run, preview and approval.
- [ ] Add crash detection and privacy-safe diagnostic bundle.
- [ ] Add safe mode and emergency stop.
- [ ] Acceptance: telemetry is accurate and maintenance never performs unapproved privileged/destructive actions.

### 19. Security and permissions
- [ ] Complete server-side default-deny authorization for every API/tool.
- [ ] Complete P0–P5 policy and resource-scoped grants.
- [ ] Complete exact-argument, single-use, expiring approvals and side-effect audit.
- [ ] Add emergency stop and independent agent/tool/provider disable.
- [ ] Complete loopback IPC authentication, origin/CSRF protection and minimal Tauri capabilities.
- [ ] Complete OS secret storage, rotation/revocation and secret scanning.
- [ ] Add security suites for path escape, SSRF/DNS rebinding, prompt injection, replay and sandbox boundaries.
- [ ] Add safe download/document handling and OAuth scope review.
- [ ] Review threat model for every new tool, worker, integration and data flow.
- [ ] Complete independent security review and resolve all critical/high findings.
- [ ] Acceptance: threat-model scenarios pass; no unresolved critical/high findings.

### 20. Workflow automation
- [ ] Add workflow builder for triggers, conditions, actions and branches.
- [ ] Add durable scheduler, time zones, recurrence and missed-run policy.
- [ ] Add workflow versioning, validation, dry-run and preview.
- [ ] Add approval gates and scoped credentials.
- [ ] Add durable state, retries, cancellation, checkpoints and recovery.
- [ ] Add history, step logs, notifications and disable controls.
- [ ] Acceptance: users can create/inspect/pause/resume/cancel workflows safely.

### 21. Desktop interface and experience
- [ ] Complete dashboard with truthful service/provider/task/worker/resource status.
- [ ] Complete streaming conversation, history, context controls and interruption.
- [ ] Complete task monitor with live progress, step trace, cancellation and recovery.
- [ ] Add HUD/compact mode and configurable layouts.
- [ ] Complete settings for models, privacy, voice, integrations and budgets.
- [ ] Add plugin/integration manager with scopes, health, connect/disconnect/revoke.
- [ ] Add notification center and proactive controls.
- [ ] Complete accessibility and localization-ready UI.
- [ ] Add error boundaries, offline/degraded states and recovery actions.
- [ ] Acceptance: capabilities are discoverable, understandable and controllable from the desktop UI.

### Cross-system capabilities
- [ ] Custom commands and user-defined agents/tools/workflows.
- [ ] Plugin/integration management and application-specific automation profiles.
- [ ] Voice personalization and device settings.
- [ ] Project workspaces and system-wide search.
- [ ] Conversation export/deletion including derived data.
- [ ] Backup, restore, rollback and migration recovery.
- [ ] Model usage/cost budgets, benchmarking and capability registry.
- [ ] Configuration import/export with secret-safe behavior.
- [ ] Notification routing, quiet hours and privacy/retention center.

### Reliability, operations and quality
- [ ] Finish graceful startup/shutdown and worker lifecycle.
- [ ] Add crash recovery and NEEDS_USER states for ambiguous side effects.
- [ ] Complete database backup/restore, integrity and rollback tests.
- [ ] Add scheduled backups to user-selected protected destinations.
- [ ] Add bounded queues, rate limits, backpressure and concurrency controls.
- [ ] Add resource-aware model loading/unloading and low-resource mode.
- [ ] Benchmark startup, memory, CPU/GPU, voice latency and task throughput.
- [ ] Add soak, crash/restart, corruption and recovery tests.
- [ ] Add real-Windows end-to-end tests for critical journeys.
- [ ] Complete safe-mode/emergency-stop acceptance and operational runbooks.
- [ ] Verify no secrets, user data, runtime databases, model binaries or browser profiles are tracked.

### Windows packaging and release
- [ ] Build reproducible production artifacts for desktop, backend and native helper.
- [ ] Bundle backend executable and required runtime resources.
- [ ] Complete installer, first-run setup and dependency checks.
- [ ] Test clean install, upgrade, repair, uninstall and reinstall on supported Windows versions.
- [ ] Define user-data retention/deletion during uninstall.
- [ ] Add signed update verification, key custody and rollback.
- [ ] Back up user data before schema migrations during upgrades.
- [ ] Add model download manager with checksums, disk checks, pause/resume and cleanup.
- [ ] Complete hardware/audio setup wizard.
- [ ] Add release notes, versioning, license notices, SBOM and provenance.
- [ ] Select and add a project license after dependency review.
- [ ] Sign and verify installer/update artifacts.
- [ ] Complete clean-machine install and final smoke test.

## Final release gates
- [ ] All 21 systems are **Verified** in `docs/architecture/FEATURE_ACCEPTANCE.md`.
- [ ] Every cross-system capability is implemented or removed from scope with user approval.
- [ ] All CI workflows pass on the exact release commit.
- [ ] Unit, contract, integration, end-to-end, security and performance suites pass.
- [ ] Independent security review has no unresolved critical/high findings.
- [ ] Windows clean install, upgrade, rollback, uninstall and recovery are verified.
- [ ] Backup/restore works on a clean test profile.
- [ ] No unresolved data-loss, privilege-escalation, secret-leakage or unapproved-side-effect defects.
- [ ] Documentation, runbooks, release notes, license and SBOM are complete.
- [ ] Final user acceptance test passes on the target Windows PC.

## Completed work log
- 2026-12-28 — Long-term memory implementation foundation: structured migration, hybrid local FTS/vector index, provenance and relationship records, approval-gated ingestion, conflict/supersession flow, retention cleanup, project/sensitivity scoping, export and derived deletion. Semantic model embeddings, native source adapters and exact-head/Windows acceptance remain open.

- 2026-12-28 — Central AI brain implementation foundations: provider-aware context windows, latest-turn overflow protection, task routing through the bounded planner, compare-and-set step transitions and prompt-injection/context evaluation tests. Production acceptance remains open pending exact-head CI and Windows qualification.

Move tasks here only after acceptance evidence is recorded. This log does not replace full system verification.

- 2026-12-28 — Created this tracker from the 21-system roadmap, feature acceptance register, architecture, threat model, data model, API contracts, operations guide and service registry.
- 2026-12-28 — Inventoried existing implementation foundations above; they are not counted as complete systems.

- 2026-12-28 — Backend CI passed after fixing asynchronous task-test expectations and enforcing compare-and-set specialist-step transitions; a late worker can no longer overwrite a cancelled step.
- 2026-12-28 — Tightened public research URL validation to reject port 0, require an exact HTML/XHTML media type, and move HTML parsing off the API event loop. Backend tests passed on implementation commit `856ed7d`.

- 2026-12-28 — Hardened the public research fetcher against HTTP decompression bombs: explicitly request identity encoding, reject compressed response encodings, and consume bounded raw response bytes. Added a regression test that verifies the response body is not read and the response is closed when compression is rejected. Backend CI and frontend CI passed on implementation commit `b864c5c`; native CI was still running at the time of this update.
- 2026-12-28 — Updated ADR 0011 to document the compressed-response policy and its validation evidence.
- 2026-12-28 — Added authenticated, read-only workspace storage analysis: file inventory totals, extension breakdown, largest files, and exact duplicate groups using chunked SHA-256 hashing with file-count/hash-byte budgets and change-during-scan checks. Added backend unit/API authorization tests and a desktop analysis panel. Exact-duplicate analysis is complete; near-duplicate detection, cleanup recommendations, indexing, and reversible file operations remain outstanding.
- 2026-12-28 — Added a pinned Windows-first platform baseline: Windows 11 25H2 build 26200+ x64; Python 3.14.11; Node 26.15.1; Rust 1.101.0; .NET SDK 10.0.405; WebView2 Evergreen servicing policy. CI now targets `windows-2025`. Added provisional hardware tiers and `eng/collect-hardware-inventory.ps1`; actual target-machine inventory and qualification are still pending.
- 2026-12-28 — Added Security and Supply Chain CI with Gitleaks, tracked-artifact checks, Python pip-audit/license inventory, npm audit/license inventory, RustSec audit and Cargo license metadata inventory. Added weekly Dependabot updates. On implementation head `a11657a8`, Gitleaks/artifact scan and Python/npm audits passed; Rust audit/license scan was still running. No committed dependency lockfiles have been added yet.
- 2026-12-28 — Added append-only transactional SQLite migration registry with PRAGMA user_version, schema compatibility rejection and migration/data-preservation tests.
- 2026-12-28 — Added authenticated runtime settings GET/PATCH/import/export with strict Pydantic schemas, SQLite persistence, versioned bundles and explicit secret exclusion.
- 2026-12-28 — Expanded service health reporting with stable reason codes and explicit unavailable reasons for unimplemented roadmap modules; added authenticated sanitized diagnostics and bounded process-local request metrics.
- 2026-12-28 — Added authenticated first-frame WebSocket handshake, task lifecycle events persisted to SQLite outbox, at-least-once delivery, heartbeat/disconnect detection, atomic queue admission and event backpressure.
- 2026-12-28 — Added provider/local-inference, network, CPU-worker, active-task, event-outbox and workspace-hashing limits; RAM/GPU/disk telemetry and hard resource budgets remain open.
- 2026-12-28 — Added desktop accessibility baseline (skip link, keyboard focus, ARIA alerts/labels, high-contrast and reduced-motion styles); full screen-reader and real-Windows accessibility acceptance remains open.

- 2026-12-28 — Added redaction-aware JSON logging, validated request/correlation IDs, bounded HTTP and background-task trace spans, route metrics and a session-protected diagnostics export; added regression tests. Full distributed agent/provider tracing remains open.
- 2026-12-28 — Added CPU, memory, disk and optional NVIDIA GPU-memory telemetry with admission checks for chat, provider tests, tasks and voice; added provider/research sliding-window limits and resource-budget tests/documentation.
- 2026-12-28 — Committed Windows-scoped Python `uv.lock`, frontend `package-lock.json` and Tauri `Cargo.lock`; backend/frontend/native CI and security workflows now use locked dependency resolution.
- 2026-12-28 — Added deterministic FastAPI OpenAPI export and committed generated TypeScript declarations for the full OpenAPI surface.
- 2026-12-28 — Added Playwright keyboard navigation and axe-core WCAG A/AA accessibility checks to Windows frontend CI; manual Narrator/NVDA acceptance remains open.
- 2026-12-28 — Latest PR head `991dc90c`: Backend, Frontend, Native and Security workflows are `action_required` with no jobs started; repository-side approval is needed before CI evidence can be recorded.
- 2026-12-28 — Verified Backend CI and Desktop Frontend CI pass on `dbd0b5f`; automated keyboard and WCAG A/AA accessibility checks pass. Native Desktop and locked security/license audit jobs are still running.
- 2026-12-28 — Moved RustSec audit to a separate Ubuntu job to avoid compiling the pinned audit tool on the Windows dependency-audit runner; Rust dependency auditing still targets the committed Tauri Cargo.lock. Updated required branch-protection checks accordingly.
- 2026-12-28 — Exact-head Backend CI on `5220ecce` exposed memory stop-word and ingestion status regressions; schema-version assertions were corrected in follow-up commits `b506388` and `9622a02`; all five CI workflows subsequently passed on `13d42b0`.
- 2026-12-28 — Added the first end-to-end autonomous-research search slice: configurable Brave Search API adapter, bounded ranked/deduplicated results, authenticated query endpoint and desktop search-to-safe-page-reading flow. Requires `JARVIS_BRAVE_SEARCH_API_KEY`; new feature tests and full CI are pending.


## Three-chat completion plan

### Part 1 — Core app completion (this chat)
- [x] Add persistent agent enable/disable preferences using the local settings store.
- [x] Add authenticated agent preference API with protected Main Assistant/Security agents and audit events.
- [x] Add desktop Agent Manager with enabled state, tool assignment visibility and honest reasoning-only labels.
- [x] Add scoped, read-only workspace list/search/text-read tools and an authenticated per-agent tool execution route that reuses the shared authorization, approval and idempotency path. Main, Research, Browser, Coding, Documents, Data Analyst, System and QA have explicit tool assignments; other agents remain reasoning-only.
- [x] Complete backend/frontend/native CI and Security/Supply Chain on Part 1 head `530c1dd`; all four workflows passed.
- [x] Confirm Part 1 feature acceptance and define Part 2/3 scope; PR remains draft and unmerged.

### Part 2 — Core feature integration (this chat)
- [x] Add planner-driven specialist tool calls, per-agent allowlists, read-only execution restrictions, bounded results and persisted tool outputs.
- [x] Add scoped Research web search and Personal task-list tools.
- [x] Complete bounded CSV analysis, protected endpoint, Data Analyst tool and desktop Data Workbench.
- [x] Add persistent SQLite research sessions, safe source reading, source retention and reports validated against fetched source URLs.
- [x] Add bounded TXT/Markdown/CSV/JSON/YAML/XML/DOCX extraction, Documents-agent tool and desktop Documents Workbench.
- [x] Add authenticated read-only system diagnostics and desktop System Monitor.
- [x] Add Coding-agent create-only workspace file creation, single-use approval, no-overwrite protection and SHA-256 postcondition; add Code Workbench.
- [ ] Finish exact-head CI verification: Backend, Frontend, Native Desktop and API TypeScript contract generation passed on `52f5164`; Security and Supply Chain is still running.
- [x] Update `whats left.md` and move advanced integrations into Part 3 explicitly.

### Part 3 — Advanced integrations, final qualification and release (third chat)

#### Delivered in this continuation
- [x] Restore the optional `pypdf` parser extra and regenerate the committed Windows `uv.lock`; the bundled backend build installs the PDF extra.
- [x] Keep PDF extraction bounded and read-only: 5 MB input, 250 pages, 2,000,000 output characters; reject malformed and encrypted files. OCR/scanned-PDF, layout/table preservation, XLSX and PPTX remain open.
- [x] Add SQLite migration 6 for idempotent reminder delivery and migration 7 for constrained daily, weekday, weekly and monthly recurrence.
- [x] Add an authenticated snooze endpoint; snoozing resets the delivery claim so the reminder can be delivered again at its new due time.
- [x] Add an opt-in desktop notification switch. While JARVIS is running and Windows/WebView notifications are permitted, the Reminders Workbench polls due reminders and displays desktop notifications.
- [x] Add recurrence selection and a Snooze 15m control to the desktop Reminders Workbench.
- [x] Bundle the backend with PyInstaller and configure Tauri to launch the packaged executable from its resource directory. Store runtime data under the Tauri per-user app-data directory.
- [x] Add a Windows NSIS release workflow and an executable-backend health smoke test before installer compilation.
- [x] Exact Part 3 CI on commit `60f432f`: backend, frontend/accessibility, native compile and security/supply-chain all passed; packaged backend smoke test and NSIS build/upload passed.
- [x] Make the 21-system capability matrix display live backend service states instead of hardcoded "planned" labels.

#### Delivered in this continuation
- [x] Restore the optional pypdf parser extra and regenerate the committed Windows uv.lock; the bundled backend build installs the PDF extra.
- [x] Keep PDF extraction bounded and read-only: 5 MB input, 250 pages, 2,000,000 output characters; reject malformed and encrypted files. OCR/scanned-PDF, layout/table preservation, XLSX and PPTX remain open.
- [x] Add SQLite migration 6 for idempotent reminder delivery and migration 7 for constrained daily, weekday, weekly and monthly recurrence.
- [x] Add an authenticated snooze endpoint; snoozing resets the delivery claim so the reminder can be delivered again at its new due time.
- [x] Add an opt-in desktop notification switch. While JARVIS is running and Windows/WebView notifications are permitted, the Reminders Workbench polls due reminders and displays desktop notifications.
- [x] Add recurrence selection and a Snooze 15m control to the desktop Reminders Workbench.
- [x] Add a keyless Open-Meteo weather adapter: fixed geocoding/forecast endpoints, no user-supplied URLs, disabled ambient proxies/redirects, bounded timeouts and a protected API.
- [x] Add the Weather Workbench to the desktop dashboard with current conditions, three-day forecast, timezone and source attribution.
- [x] Bundle the backend with PyInstaller and configure Tauri to launch the packaged executable from its resource directory. Store runtime data under the Tauri per-user app-data directory.
- [x] Add a Windows NSIS release workflow and an executable-backend health smoke test before installer compilation.
- [x] Exact core Part 3 CI on commit 60f432f: backend, frontend/accessibility, native compile and security/supply-chain all passed; packaged backend smoke test and NSIS build/upload passed.
- [x] Make the 21-system capability matrix display live backend service states instead of hardcoded planned labels.

#### Still not implemented / requires user configuration
- [ ] Windows desktop UI Automation: allowlisted UIA actions, single-use approvals, cancellation and post-action verification. Arbitrary shell/PowerShell or unrestricted keystrokes/clicks remain intentionally unavailable.
- [ ] Quiet hours, delivery history, missed-alert recovery when the app was closed, Windows notification scheduling independent of the running UI, and calendar sync.
- [ ] Gmail/Outlook OAuth integrations. These need registered OAuth client IDs/redirect configuration and the user's mailbox consent; sending/forwarding/deleting must remain separately approval-gated.
- [ ] Spotify/YouTube integrations and Windows media-session controls. These need provider authorization and playback-state testing.
- [ ] Home Assistant/MQTT integration. This needs an authorized Home Assistant endpoint/token or broker/device details and an allowlisted test device.
- [ ] Complete multimodal pipeline: image/video ingestion, OCR, vision routing, wake-word/interruption, microphone recovery and privacy controls.
- [ ] Extend live information beyond weather: news, maps, sports, currency and additional timestamped source adapters.
- [ ] End-to-end clean Windows install/launch/upgrade/uninstall test, persistent-data migration test, resource/performance qualification, and signed installer. CI cannot substitute for testing on the user's actual PC.
- [ ] Produce release notes, checksums and SBOM after the installer artifact is accepted.

#### Latest qualification evidence
- Exact core Part 3 qualification head: `60f432f1a41f9cb57376e760d24cec5c9180f178`; backend, frontend/accessibility, native and security/supply-chain workflows all passed, as did the packaged backend smoke test and NSIS installer upload.
- Follow-up recurrence/snooze and weather integration commits are undergoing a new exact-head CI and Windows bundle run; do not treat the earlier `60f432f` installer as containing these latest changes.
- Backend CI: passed (Ruff + full pytest suite), run [52298339321](https://github.com/siddharth-dahiya-1234/JARVIS/actions/runs/52298339321).
- Desktop Frontend CI: passed, run [52298339520](https://github.com/siddharth-dahiya-1234/JARVIS/actions/runs/52298339520).
- Native Desktop CI: passed, run [52298339427](https://github.com/siddharth-dahiya-1234/JARVIS/actions/runs/52298339427).
- Security and Supply Chain: dependency/license audit, RustSec/license audit and secret/artifact scan all passed, run [52298339322](https://github.com/siddharth-dahiya-1234/JARVIS/actions/runs/52298339322).
- Windows NSIS installer workflow passed on earlier commit `bcb4bb6b5ee4140c0ca4cb7b48b5d53d87208664`; artifact `jarvis-windows-installer` uploaded by run [52297788300](https://github.com/siddharth-dahiya-1234/JARVIS/actions/runs/52297788300). It is not a current-head installer.
- Follow-up commit `e264663` makes the service registry report local reminders as DEGRADED (rather than unavailable) and reports PDF parser readiness from the actual optional dependency. Commit `7264602` adds service-health assertions; exact-head CI is pending for these two commits.
- PR #2 remains draft and stacked on PR #1 (`feat/secure-browser-fetch`). Keep it unmerged until the dependent PR sequence and Windows acceptance are complete.

## Part 1 completion log
- 2026-12-28 — Verified exact Part 1 head `530c1dd5375ab7987c5e3f7cf0db36ebe187bef8`: Backend CI, Desktop Frontend CI, Native Desktop CI and Security/Supply Chain all passed. Part 1 is complete and verified.
- 2026-12-28 — Scoped workspace tools are registered as read-only; agent-specific execution rejects unassigned tools and routes allowed calls through the shared authorization/approval/idempotency implementation. Backend CI found one stale test label (TOOL_BACKED vs TOOLS_ASSIGNED); corrected in the next commit before final Part 1 verification.
- 2026-12-28 — Part 1 started from d3aef4b20fd065e3d4b4922c21cdae3da043aa1f; Backend, Frontend, Native Desktop and Security/Supply Chain workflows were all passing on that baseline.

- 2026-12-28 — Added persisted agent controls, protected core agents, audit events, desktop Agent Manager, scoped read-only workspace tools, and agent-specific tool execution through the existing authorization/approval/idempotency path (commits 362c8dc, 11bed5d, 9a8765d, c8432a6). Exact-head CI on the latest branch head is blocked before jobs start with GitHub Actions conclusion action_required. The backend run on c8432a6 failed on the stale TOOL_BACKED assertion; the assertion was corrected in 99da617. Backend passed on 11bed5d before the additional scoped-workspace slice. Approve the pending PR workflows in GitHub Actions, then record exact-head results before declaring Part 1 verified.

- 2026-12-28 — Part 1 feature implementation reached branch head 99da617d16b4a6cf6e2989f58b72edba2c5b5dbc. Automated release-style verification remains gated on GitHub Actions workflow approval; the draft PR remains open and unmerged.

## Part 2 progress log
- 2026-12-28 — Data Analyst CSV analysis slice is verified: Backend, Frontend, Native Desktop and Security/Supply Chain passed on `68d5fc1`. Bounded read-only parsing, summaries, protected API, scoped tool and desktop workbench are complete.
- 2026-12-28 — Implemented Data Analyst CSV vertical slice in commit `347e9ff`: 2 MB / 10,000-row / 100-column limits, numeric and categorical summaries, missing-value counts, sample preview, read-only semantics, protected endpoint, agent-scoped tool, desktop CSV picker/workbench and tests. OpenAPI contract generation completed as `a2b1835`; PR checks currently return `action_required` before jobs start, so this slice remains unverified until workflow approval and a clean exact-head run.
- 2026-12-28 — Started CSV analysis vertical slice: bounded read-only workspace CSV parser, protected analysis endpoint, scoped Data Analyst tool and desktop Data Workbench. CI pending on this implementation.

- 2026-12-28 — Part 2 research-session vertical slice implemented: SQLite migration 4, saved search results, source extraction persistence, safe re-fetch, report synthesis restricted to fetched URLs, list/open/delete API and desktop saved-session/report UI. Database/API tests added; exact-head CI pending.

- 2026-12-28 — Research-session CI triage: backend on `39992e5` passed all but one stale schema-manifest assertion (expected 3, actual 4); frontend build found the session header helper needed an explicit `Record<string, string>` type. Both are corrected in the current Part 2 changes. Persistent research, source extraction and cited reports are implemented; exact-head CI still pending.
- 2026-12-28 — Added a safe DOCX/text document extraction slice with size and archive-entry limits, no macro execution, protected API, Documents-agent tool and desktop Documents Workbench. PDF extraction is not yet implemented.

- 2026-12-28 — Part 2 system-monitor slice in progress: authenticated read-only CPU/memory/disk/uptime/top-process snapshot, System-agent tool and desktop System Monitor panel. No process command lines, environment variables or process-control actions are exposed.

- 2026-12-28 — Added tool-aware specialist orchestration: planner can request up to three registered read-only tools per step; orchestrator enforces each agent’s explicit tool allowlist, rejects side-effect/privileged tools, executes through the shared authorization registry, and passes/persists verified results for specialist reasoning. Tests cover allowed execution and unassigned-tool denial. CI pending.

- 2026-12-28 — Added bounded research.search_web and tasks.list read-only tools for Research and Personal agents. Tool outputs are now capped at 256 KiB before being returned to a model; task-list results expose only task metadata, not stored result payloads.

- 2026-12-28 — Part 2 backend CI on `1a44de1` found one test-order/state leak: the research-agent preference had been disabled by an earlier persistence test. The research tool test now explicitly enables the agent before exercising its scoped tool. 200 other backend tests passed in that run.

- 2026-12-28 — Added approval-gated `workspace.create_text`: create-only, no overwrite, relative workspace path, allowlisted text/code extensions, 100 KB cap, exclusive file creation and SHA-256 postcondition verification. Coding Agent receives the tool; Code Workbench requests a single-use argument-bound approval, then executes only after explicit approval. Added service/API tests.

- 2026-12-28 — Coding workbench added: Coding Agent can request creation of new source/text files only; existing files are never overwritten, content and extensions are bounded, and execution requires a single-use approval bound to exact arguments plus SHA-256 postcondition verification. Backend/Frontend/Native CI passed on parent `1b355b0`; Security/Supply Chain was still running at last check. New exact-head verification is pending.

- 2026-12-28 — Part 2 feature implementation reached code head `52f51642f501d0a659063ed73066500c4845b7b1`. Backend CI, Desktop Frontend CI, Native Desktop CI and API TypeScript contract generation passed on that head; Security and Supply Chain remains in progress. Part 2 is feature-complete for its scoped core-integration set, with final two workflow results pending. Advanced PDF, Windows automation, communications/media and smart-home work is explicitly assigned to Part 3.

- 2026-12-28 — Reminder integration hardening: agent-created reminders now preserve recurrence and reject malformed recurrence values; the reminder tool schema exposes recurrence. Reminder create/update APIs now validate IANA time zones at the request boundary, preventing invalid zones from being persisted and later breaking recurrence delivery. Added regression tests for agent recurrence propagation and invalid create/update time zones. Exact-head CI and Windows installer qualification are pending on 77040c2.
