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
| 12 | Productivity manager | Local tasks/reminders with time zones, daily/weekday/weekly/monthly recurrence, snooze and opt-in running-app notifications are implemented; calendar sync, quiet hours and OS-level delivery remain open | In Development |
| 13 | Communication manager | Mail search/read, draft preview, scoped OAuth, send confirmation and audit | Planned |
| 14 | Entertainment/media | Search and playback controls with independent provider adapters | Planned |
| 15 | Live information | Authenticated Open-Meteo city geocoding, current weather and three-day forecast with source/time attribution are implemented; news, maps, sports and currency remain open | In Development |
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

Current implementation update (2026-12-28): the current vertical slice includes provider-backed multi-turn chat; SQLite conversations with resume, auto-titles and deletion; local full-text memories with create, search, edit and delete; bounded model-reasoning specialist orchestration with persisted steps; persistent tasks with restart recovery, atomic claims, and authenticated user cancellation; authenticated read-only workspace file listing/search/preview; provider-key save/remove through the OS credential vault; single-use approvals and redacted audit events; private API session enforcement; and a React/Tauri desktop console. Voice includes local faster-whisper transcription, bounded authenticated audio uploads, push-to-talk recording UI and system-voice playback. Windows Credential Manager and native backend process management compile in CI. The Windows release workflow has successfully bundled the backend, started it in a health smoke test and produced a Tauri NSIS installer artifact. The browser research fetcher uses DNS-pinned transport, redirect/size/time limits, HTML extraction and source URLs. Workspace storage includes bounded inventory analysis and exact duplicate detection. Part 3 adds bounded PDF text extraction, local recurring reminders with snooze and opt-in desktop notifications, and a keyless Open-Meteo weather workbench. These are verified component slices, not completion of all 21 end-to-end systems; see the Part 3 table and CI evidence below. Interactive browser automation, vision, native UI automation, mail/media/smart-home providers, advanced voice and full Windows target-PC acceptance remain open.


## Part 3 implementation status (2026-12-28; exact-head CI verified)

| Workstream | Implemented now | Remaining acceptance evidence |
|---|---|---|
| PDF documents | Optional `pypdf` extra restored in the backend manifest and lockfile; bounded page-aware extraction, Documents Workbench discovery and validation | OCR/scanned PDFs, layout/table fidelity and Office formats remain open. |
| Productivity | SQLite reminder CRUD, timezone-aware UTC storage, daily/weekday/weekly/monthly recurrence, snooze, atomic due-item claim, idempotent delivery state and opt-in desktop notifications while the app is running | Quiet hours, missed-alert recovery, independent Windows scheduler and external calendar sync remain open. |
| Windows desktop automation | No unrestricted shell, PowerShell, arbitrary keystroke or click execution is exposed | Implement a UIA-first native helper with allowlisted targets, preview, single-use approval, cancellation and post-action verification. |
| Browser agent | DNS-pinned, read-only public HTTPS page research with bounded redirects, response size and timeouts | Interactive Playwright workflows, isolated profiles, download safety and MFA/CAPTCHA pause remain open. |
| Communication | Credential-vault foundation and approval framework exist | Gmail/Outlook OAuth, mailbox read/search, draft preview and separately approved send actions require provider setup and consent. |
| Media | No external provider is assumed configured | Spotify/YouTube/local media adapters and playback-state verification remain open. |
| Smart home | No home endpoint or device credentials are assumed configured | Home Assistant/MQTT discovery, allowlists and per-action verification require a reachable authorized test system. |
| Multimodal / voice | Bounded audio upload, optional local Whisper STT, push-to-talk UI and system TTS | Image/video ingestion, OCR, vision routing, wake-word, barge-in and device recovery remain open. |
| Windows bundle | PyInstaller backend bundle and Tauri NSIS installer workflow succeeded on commit `bcb4bb6`; artifact `jarvis-windows-installer` was uploaded | Rebuild on current head, install/launch/upgrade/uninstall and persistent-data checks on a clean Windows machine remain open. |
| Qualification | Backend, frontend, native compile and all security/supply-chain jobs passed on exact head `d7c3db3` | Target-PC hardware, Windows UI/device acceptance, performance, signing, release notes, checksum and SBOM remain open. |

The Part 3 branch is not release-qualified until the remaining Windows and external-provider acceptance tests pass. A CI pass or an installer artifact is not a substitute for testing the installed app on the target PC.
