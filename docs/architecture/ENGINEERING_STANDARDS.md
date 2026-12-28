# JARVIS Engineering Standards

## Code organization

- Keep domain logic independent from UI, model provider SDKs and OS-specific adapters.
- One module owns each domain capability.
- Use dependency injection at integration boundaries.
- Avoid circular imports and global mutable state.
- Do not create a distributed microservice for a module without demonstrated isolation/scaling need.
- Use typed interfaces and versioned contracts.

## Python

- Supported baseline: Windows 11 25H2+ x64; CI uses `windows-2025`.
- Exact toolchain pins: Python 3.14.11 (`.python-version`), Node 26.15.1 (`.nvmrc`), Rust 1.101.0 (`rust-toolchain.toml`), and .NET SDK 10.0.405 (`global.json`). WebView2 uses the self-updating Evergreen Runtime by design; see `docs/architecture/PLATFORM_SUPPORT.md`.
- The intended target PC must be inventoried with `eng/collect-hardware-inventory.ps1` before hardware tiers are declared supported.
- Type hints for public functions and boundaries.
- Pydantic models for external/tool/API payloads.
- Ruff for lint/format; mypy or pyright for static checking.
- pytest for tests; async tests for async services.
- Async I/O for network and file operations.
- CPU-heavy operations in bounded process workers.
- No blocking work on API event loop.
- No broad exception swallowing; map exceptions to stable error codes.
- Use timeouts, cancellation and resource limits on all provider/worker calls.

## Frontend

- React + TypeScript strict mode.
- Typed API contracts generated/shared from backend schemas where feasible.
- Centralized state only for shared durable UI state; local component state otherwise.
- Accessible semantics, keyboard navigation and reduced-motion support.
- Shared versioned TypeScript API/event types live in `src/api-contracts.ts`; regenerate/update them with backend contract changes.
- No API keys or authorization secrets in frontend bundles.
- Avoid mock data in production dashboards; show unavailable state honestly.

## Native Windows code

- .NET helper has a narrow command surface and strict schemas.
- No arbitrary PowerShell command pass-through.
- No silent UAC elevation.
- Explicit process lifecycle and IPC authentication.
- Test Windows-specific behavior on a Windows runner/device.

## Dependencies and builds

- Pin direct and transitive dependencies in committed lock files. Current repository still lacks committed Python, npm and Cargo lockfiles; do not treat toolchain pins or CI-generated resolution as dependency lock coverage.
- Prefer stable releases for critical runtime components.
- Review maintenance, license, security advisories and Windows wheel availability.
- Security and Supply Chain CI runs Gitleaks, `pip-audit`, `npm audit`, RustSec `cargo audit`, Python/npm/Rust license inventory and tracked-artifact policy checks.
- Dependabot opens weekly update PRs for pip, npm, Cargo and GitHub Actions.
- Record material dependency choices in ADRs.
- Reproducible build commands documented.
- Dependency update PRs run full CI.

## Security

- Never commit secrets, private signing keys, tokens, user data, databases, model binaries or browser profiles.
- Use OS-protected credential storage.
- Default-deny tool permissions.
- Validate arguments and canonicalize paths.
- Treat all external content as untrusted.
- Require approvals for consequential side effects.
- Log action metadata without sensitive payloads.

## Reliability and observability

- Each service exposes health/readiness.
- Use validated request IDs/correlation context for HTTP logs; diagnostics expose sanitized process-local HTTP metrics.
- Durable task lifecycle events are stored in a SQLite outbox and delivered over a session-authenticated WebSocket.
- Distributed trace spans, per-worker resource telemetry and long-term metrics retention remain required.
- Structured logs with stable event/error codes.
- All long operations show progress and can be cancelled.
- Retry only transient failures and idempotent operations.
- Persist critical task state before side effects.
- Verify external side effects before reporting success.
- Graceful shutdown and safe restart behavior.

## Testing

- Unit tests for domain and policy logic.
- Contract tests for tool/API schemas.
- Integration tests with deterministic fakes.
- End-to-end tests for user workflows.
- Security tests for authorization and sandbox boundaries.
- Performance tests on target hardware.
- Windows-native build and UI smoke tests.
- Tests must not require real credentials by default.

## Pull requests and changes

- One coherent change per PR.
- Include tests and documentation updates.
- Explain risks and migration impact.
- Never force-push or rewrite user history without explicit agreement.
- Use conventional commit messages where practical.
- No feature marked complete without acceptance evidence.