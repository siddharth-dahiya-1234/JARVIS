# J.A.R.V.I.S.

**A Windows-first personal AI operating system.**

JARVIS is a planned Windows desktop assistant combining natural voice interaction, AI reasoning, persistent memory, specialist agents, browser and desktop automation, multimodal understanding, productivity, communication, media, research, system diagnostics, smart-home integrations, and user-defined workflows.

> This repository is in active implementation. The presence of a capability in the roadmap does not mean it is implemented yet; see the status table and feature acceptance register for verified scope.

## Product scope

The full product scope contains 21 systems. All remain included; implementation is staged:

1. Central AI brain
2. Long-term memory
3. Multi-agent intelligence
4. Autonomous research
5. Advanced voice
6. Computer vision
7. Multimodal understanding
8. Windows computer control
9. Browser automation
10. File and storage intelligence
11. Software development intelligence
12. Personal productivity
13. Communication management
14. Entertainment and media
15. Live information
16. Smart home and IoT
17. Proactive intelligence
18. System administration and diagnostics
19. Security and permissions
20. Workflow automation
21. Desktop interface and experience

## Platform

- Initial target: Windows desktop PC only.
- Desktop shell: Tauri 2.
- Frontend: React + TypeScript.
- Backend: Python + FastAPI.
- Native Windows integration: small .NET helper where needed.
- Storage: local SQLite with migrations and full-text search.
- AI: provider adapters for cloud and local models.

Mobile apps are not part of the initial release.

## Documentation

Start here:

- [System architecture](docs/architecture/JARVIS_SYSTEM_ARCHITECTURE.md)
- [Architecture decisions](docs/decisions/README.md)
- [Security threat model](docs/architecture/SECURITY_THREAT_MODEL.md)
- [Desktop security console setup](docs/SECURITY_CONSOLE.md)
- [Local Windows development and backend startup](docs/LOCAL_DEVELOPMENT.md)
- [Service registry](docs/architecture/SERVICE_REGISTRY.md)
- [Feature acceptance register](docs/architecture/FEATURE_ACCEPTANCE.md)
- [Implementation roadmap](docs/architecture/IMPLEMENTATION_ROADMAP.md)
- [What's left — project completion tracker](whats%20left.md)
- [Engineering standards](docs/architecture/ENGINEERING_STANDARDS.md)
- [Platform support and exact toolchain pins](docs/architecture/PLATFORM_SUPPORT.md)
- [Required branch protection](docs/BRANCH_PROTECTION.md)
- [Windows hardware inventory script](eng/collect-hardware-inventory.ps1)

## Development status

| Area | Status |
|---|---|
| Product scope | Defined |
| Architecture baseline | Documented |
| Security model | Default-deny tool policies, single-use approvals, redacted audit trail, session-protected private APIs, bounded workspace content search, provider-key management and connection diagnostics, browser-origin filtering and desktop approval console implemented; native Windows Credential Manager bridge and backend process lifecycle awaiting native CI verification |
| Service contracts | Versioned API/tool manifest, shared TypeScript event/health/diagnostics contracts and authenticated durable task event stream implemented; full generated coverage of every endpoint remains outstanding |
| Application code | Desktop/backend vertical slice, native backend start/stop/restart and logs, saved/resumable/deletable conversations, editable/deletable local memories, provider credential controls, read-only workspace browser, background tasks and multi-agent reasoning committed |
| Windows frontend build | Production frontend build verified by CI; task orchestration, specialist-step details, conversation manager, memory manager and push-to-talk voice controls added |
| Backend lint/tests | Backend lint and tests are continuously checked in CI; this branch adds migration, event-outbox, queue-budget, configuration, health-registry and diagnostics tests (latest run pending) |
| Model providers | OpenAI, Anthropic, Gemini and Ollama adapters implemented; credentials remain user-supplied |
| Memory | Structured SQLite memory schema, provenance/confidence/sensitivity/expiry, project scope, FTS5 + rebuildable local vector index, approved ingestion endpoint, conflict/supersession history, retention cleanup, export/delete APIs and desktop export/delete controls implemented; model-based semantic embeddings and native file/integration connectors remain outstanding |
| Agents/tools | Specialist-agent reasoning orchestration, persisted task steps, and single-use approval-gated tool execution foundation implemented |
| Engineering foundation | Python 3.12.16, Node 26.15.1 LTS, Rust 1.101.0, .NET 10.0.405 and Windows 11 25H2+ x64 baseline pinned; secret/dependency/license/artifact scan workflow and Dependabot added. Target PC inventory, committed dependency lockfiles and GitHub branch protection still require owner/device action. |
| Autonomous research | Authenticated Brave Search API adapter with ranked/deduplicated results and desktop search-to-safe-page-reading flow; requires `JARVIS_BRAVE_SEARCH_API_KEY`. Direct page reading retains DNS-pinned SSRF protections. |
| Voice/desktop/browser agents | Local push-to-talk speech-to-text API using optional faster-whisper, authenticated bounded audio uploads, microphone recording UI and system-voice playback added; continuous wake-word, browser automation and Windows UI automation remain outstanding. Native backend process management is implemented for development; packaged backend distribution remains unfinished |

## Principles

- Local-first user data.
- Cloud and local AI through adapters.
- Least privilege and explicit approvals.
- No model-generated raw command execution.
- Durable, observable and cancellable tasks.
- Independent, testable modules.
- No success claims without verification.
- Secrets and runtime data never committed.

## Contributions and changes

Architecture-changing decisions must be recorded as an ADR under `docs/decisions/`. Keep modules small, define contracts at boundaries, add tests with features, and update the feature acceptance register when capability status changes.

## License

No license has been selected yet. Until a license is added, all rights are reserved by default.

## Web search setup

Set `JARVIS_BRAVE_SEARCH_API_KEY` in the backend environment to enable query-based public-web search. The key is read from the process environment and is not included in user settings exports or API responses. Search results are untrusted metadata; selected URLs are passed through the existing DNS-pinned HTTPS reader before page content is extracted.

## Browser research security foundation

The authenticated browser research endpoints validate public HTTPS destinations, pin each request to a validated public DNS answer, preserve origin TLS hostname verification, and revalidate every redirect. Responses are streamed with byte ceilings and timeouts; only HTML/XHTML is accepted. `POST /api/v1/browser/research` returns readable text, page title/description, redirect count and the final source URL for citation. Extracted page text is untrusted data and must never be treated as instructions. This is a read-only research fetcher, not a JavaScript browser or general-purpose download facility.


## Optional PDF extraction

The Documents Workbench accepts PDF files. To enable actual PDF text extraction, install the optional parser dependency from the backend project:

```powershell
uv sync --project apps/backend --extra pdf
```

PDF input is read-only and bounded to 5 MB and 250 pages. Encrypted, malformed, or oversized files are rejected. Text is returned with page markers; scanned-image OCR and layout/table preservation are not yet implemented. The base CI lockfile intentionally does not include the optional parser, so PDF extraction tests run when the PDF extra is installed.

## Local reminders

JARVIS stores reminders in its local SQLite database. The authenticated `/api/v1/reminders` endpoints support creating, listing, updating/completing, and deleting reminders. Due times are stored in UTC with the selected IANA time-zone identifier retained for display. This release does not yet run a Windows notification scheduler or sync to Google/Outlook calendars.


## Optional PDF extraction

The Documents Workbench accepts PDF files. To enable actual PDF text extraction, install the optional parser dependency from the backend project:

```powershell
uv sync --project apps/backend --extra pdf
```

PDF input is read-only and bounded to 5 MB and 250 pages. Encrypted, malformed, or oversized files are rejected. Text is returned with page markers; scanned-image OCR and layout/table preservation are not yet implemented. The base CI lockfile intentionally does not include the optional parser, so PDF extraction tests run when the PDF extra is installed.

## Local reminders

JARVIS stores reminders in its local SQLite database. The authenticated `/api/v1/reminders` endpoints support creating, listing, updating/completing, and deleting reminders. Due times are stored in UTC with the selected IANA time-zone identifier retained for display. This release does not yet run a Windows notification scheduler or sync to Google/Outlook calendars.
