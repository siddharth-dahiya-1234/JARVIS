# JARVIS Feature Acceptance Register

All 21 systems are in scope. Status starts at **Planned**. Change a status only when the acceptance evidence exists.

Status vocabulary: Planned → In Design → In Development → Implemented → Verified. A feature can also be Blocked, with a documented reason.

| # | System | Minimum acceptance evidence | Status |
|---:|---|---|---|
| 1 | Central AI brain | Contextual multi-turn interaction; tool routing; bounded planning; provider fallback; verified outputs | In Development |
| 2 | Long-term memory | Structured and semantic retrieval; provenance; correction; deletion; retention controls | In Development |
| 3 | Multi-agent intelligence | Specialist agents, narrow tools, handoffs, budgets, cancellation and traceability | In Development |
| 4 | Autonomous research | Multi-source search, page/PDF reading, source quality, citations and claim comparison | Planned |
| 5 | Advanced voice | Local wake mode, push-to-talk, STT/TTS, interruption, device recovery and privacy indicator | Planned |
| 6 | Computer vision | Image/screenshot understanding, OCR, visual controls, confidence and safe fallback | Planned |
| 7 | Multimodal understanding | Mixed text/audio/image/video/document input with grounded outputs | Planned |
| 8 | Windows computer control | UIA-first interaction, scoped actions, approval and post-action verification | Planned |
| 9 | Browser agent | Playwright DOM-first workflows, isolated profiles, download safety and MFA/CAPTCHA pause | Planned |
| 10 | Files and storage | Natural-language search, safe organization, duplicate detection, dry-run, recovery and backup | In Development |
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

Current implementation update (2026-12-28): the backend now includes an explicit task execution endpoint and a bounded multi-agent reasoning orchestrator. Specialist plans are limited to five steps, agent IDs are checked against the registry, and step states/results are persisted in SQLite. This does not yet grant agents external tool, browser, or desktop permissions.


Current implementation update (2026-12-28): central chat/provider routing, SQLite full-text memory, bounded specialist reasoning, read-only workspace file access, task persistence/recovery, the desktop dashboard, and approval/audit foundations are under active development. Windows Credential Manager integration is implemented in the Tauri bridge and is awaiting native CI verification. None of these systems is marked Verified until the full acceptance criteria and Windows end-to-end checks pass.
