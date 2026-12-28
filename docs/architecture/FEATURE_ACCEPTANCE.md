# JARVIS Feature Acceptance Register

All 21 systems are in scope. Status starts at **Planned**. Change a status only when the acceptance evidence exists.

Status vocabulary: Planned → In Design → In Development → Implemented → Verified. A feature can also be Blocked, with a documented reason.

| # | System | Minimum acceptance evidence | Status |
|---:|---|---|---|
| 1 | Central AI brain | Contextual multi-turn interaction; tool routing; bounded planning; provider fallback; verified outputs | In Development |
| 2 | Long-term memory | Structured and semantic retrieval; provenance; correction; deletion; retention controls | In Development |
| 3 | Multi-agent intelligence | Specialist agents, narrow tools, handoffs, budgets, cancellation and traceability | In Development |
| 4 | Autonomous research | Multi-source search, page/PDF reading, source quality, citations and claim comparison | In Development |
| 5 | Advanced voice | Local wake mode, push-to-talk, STT/TTS, interruption, device recovery and privacy indicator | In Development |
| 6 | Computer vision | Image/screenshot understanding, OCR, visual controls, confidence and safe fallback | Planned |
| 7 | Multimodal understanding | Mixed text/audio/image/video/document input with grounded outputs | Planned |
| 8 | Windows computer control | UIA-first interaction, scoped actions, approval and post-action verification | Planned |
| 9 | Browser agent | Playwright DOM-first workflows, isolated profiles, download safety and MFA/CAPTCHA pause | Planned |
| 10 | Files and storage | Natural-language search, bounded read-only inventory, exact duplicate detection, safe organization, dry-run, recovery and backup | In Development |
| 11 | Coding intelligence | Project-scoped code changes, isolated execution, test runs, Git diff and approval | Planned |
| 12 | Productivity manager | Tasks, reminders, calendars, recurrence, time zones and daily summaries | Planned |
| 13 | Communication manager | Mail search/read, draft preview, scoped OAuth, send confirmation and audit | Planned |
| 14 | Entertainment/media | Search and playback controls with independent provider adapters | Planned |
| 15 | Live information | Weather/news/maps/sports/time/currency from current providers with timestamps and source attribution | Planned |
| 16 | Smart home/IoT | Device discovery, state, allowlists, command verification and sensitive-action approval | Planned |
| 17 | Proactive intelligence | User-configured triggers, quiet hours, rate limits, explanations and disable controls | Planned |
| 18 | System administration | Accurate telemetry, diagnostics, safe recommendations and gated maintenance | Planned |
| 19 | Security and permissions | Backend default-deny policy, approvals, protected secrets, audit and emergency stop | In Development |
| 20 | Workflow automation | User-defined workflows, event/time triggers, durable state, cancellation and recovery | Planned |
| 21 | Interface and experience | Dashboard, HUD, compact mode, task view, accessibility and real service status | In Development |

## Cross-system acceptance gates

No system is verified until it also meets:

1. Unit, contract and integration tests.
2. Explicit failure and recovery behavior.
3. Permission and resource boundary tests.
4. Useful user-visible error and unavailable states.
5. Logging with correlation IDs and sensitive-data redaction.
6. Documentation and setup instructions.
7. Target Windows hardware testing.

## Additional cross-cutting capabilities

These are included in scope and must be assigned to owner modules:

- Custom commands and user-defined agents/tools/workflows.
- Plugin and integration management.
- Application-specific automation profiles.
- Voice personalization and device settings.
- Project workspaces and system-wide search.
- Conversation export and user-controlled deletion.
- Backup and restoration.
- Model usage and API cost tracking.
- Model benchmarking and capability registry.
- Health checks, self-diagnostics and crash recovery.
- Configuration import/export.
- Signed application updates.

## Evidence policy

A passing unit test alone does not prove a user-facing capability works. Use integration and end-to-end evidence. Never change status based on a placeholder, mock-only UI, or untested code path.

Current implementation update (2026-12-28): the current vertical slice includes provider-backed multi-turn chat; SQLite conversations with resume, auto-titles and deletion; local full-text memories with create, search, edit and delete; bounded model-reasoning specialist orchestration with persisted steps; persistent tasks with restart recovery, atomic claims, and authenticated user cancellation; authenticated read-only workspace file listing/search/preview; provider-key save/remove through the OS credential vault; single-use approvals and redacted audit events; private API session enforcement; and a React/Tauri desktop console. The voice foundation now includes a local faster-whisper transcription service, bounded authenticated audio uploads, push-to-talk recording UI and system-voice playback. The native layer contains Windows Credential Manager commands and a development backend process manager with log capture; Windows native compilation is still under verification after adding a generated fallback icon. Continuous wake-word, interruption/barge-in, interactive browser automation, vision, native UI automation, external integrations, production packaging and full acceptance evidence remain outstanding. A bounded public HTTPS research fetcher is now in development: DNS-pinned transport, redirect/size/time limits, HTML extraction, source URLs and orchestrated task context are implemented on a draft PR. Workspace storage now has authenticated read-only inventory analysis, largest-file and extension summaries, and exact duplicate detection using bounded chunked hashing; near-duplicate detection and reversible cleanup remain outstanding. These are active foundation capabilities, not completed end-to-end versions of the 21 systems.


## Part 3 implementation status (2026-12-28)

| Workstream | Repository change | Acceptance status / remaining evidence |
|---|---|---|
| PDF documents | Optional `pypdf` extra; bounded page-aware read-only extraction; Documents Workbench file discovery; malformed/path-scope checks | PDF discovery and extraction adapter are implemented, but the parser dependency is currently absent from the manifest. Extraction returns HTTP 503 until `pypdf` is restored and uv.lock is regenerated; parser tests are skipped until then. OCR, tables, Office spreadsheets/presentations and layout fidelity remain open. |
| Productivity | SQLite migration 5 for timezone-aware local reminders; protected CRUD API; Personal Agent reminder tool contracts; desktop Reminders Workbench | Feature implemented; automated scheduler/notification delivery, recurring reminders and calendar sync remain open. |
| Windows desktop automation | No generic command, shell, key-injection or click-execution path was added | Still blocked on a native UI Automation helper with allowlisted targets, user-visible action preview, backend approval binding and post-action verification. |
| Email and communication | No OAuth tokens or account connection are assumed | Gmail/Outlook adapters and send-after-preview approval remain unimplemented pending provider setup and credential consent. |
| Media | No playback provider or user account is assumed | Spotify/YouTube/local media adapters and playback verification remain unimplemented. |
| Smart home | No home-network endpoint or device credentials are assumed | Home Assistant/MQTT discovery, device allowlists and per-action verification remain unimplemented pending a reachable test instance. |
| Multimodal | Existing push-to-talk transcription and text-to-speech foundations remain | Wake word, image/video input, OCR, vision model routing, barge-in and device recovery remain open. |
| Qualification / release | Existing Part 1/2 PR head had 4/4 backend, frontend/accessibility, native compile and security/supply-chain workflows pass | New Part 3 branch has not been executed in CI yet. Full Windows install/upgrade/uninstall, app/backend packaged lifecycle, clean-machine smoke test, accessibility hardware test, performance and threat-model qualification remain open. |

Part 3 is not release-qualified until all remaining rows have end-to-end Windows evidence. Never infer that a UI placeholder or a passing compile constitutes a working integration.


## Part 3 implementation status (2026-12-28)

| Workstream | Repository change | Acceptance status / remaining evidence |
|---|---|---|
| PDF documents | Optional `pypdf` extra; bounded page-aware read-only extraction; Documents Workbench file discovery; malformed/path-scope checks | Implemented as an optional capability. Install `uv sync --project apps/backend --extra pdf`; parser-specific test and real PDFs still need Windows CI/runtime verification. OCR, tables, Office spreadsheets/presentations and layout fidelity remain open. |
| Productivity | SQLite migration 5 for timezone-aware local reminders; protected CRUD API; Personal Agent reminder tool contracts; desktop Reminders Workbench | Feature implemented; automated scheduler/notification delivery, recurring reminders and calendar sync remain open. |
| Windows desktop automation | No generic command, shell, key-injection or click-execution path was added | Still blocked on a native UI Automation helper with allowlisted targets, user-visible action preview, backend approval binding and post-action verification. |
| Email and communication | No OAuth tokens or account connection are assumed | Gmail/Outlook adapters and send-after-preview approval remain unimplemented pending provider setup and credential consent. |
| Media | No playback provider or user account is assumed | Spotify/YouTube/local media adapters and playback verification remain unimplemented. |
| Smart home | No home-network endpoint or device credentials are assumed | Home Assistant/MQTT discovery, device allowlists and per-action verification remain unimplemented pending a reachable test instance. |
| Multimodal | Existing push-to-talk transcription and text-to-speech foundations remain | Wake word, image/video input, OCR, vision model routing, barge-in and device recovery remain open. |
| Qualification / release | Existing Part 1/2 PR head had 4/4 backend, frontend/accessibility, native compile and security/supply-chain workflows pass | New Part 3 branch has not been executed in CI yet. Full Windows install/upgrade/uninstall, app/backend packaged lifecycle, clean-machine smoke test, accessibility hardware test, performance and threat-model qualification remain open. |

Part 3 is not release-qualified until all remaining rows have end-to-end Windows evidence. Never infer that a UI placeholder or a passing compile constitutes a working integration.
