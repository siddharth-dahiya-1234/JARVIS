# JARVIS Engineering Standards

## Code organization

- Keep domain logic independent from UI, model provider SDKs and OS-specific adapters.
- One module owns each domain capability.
- Use dependency injection at integration boundaries.
- Avoid circular imports and global mutable state.
- Do not create a distributed microservice for a module without demonstrated isolation/scaling need.
- Use typed interfaces and versioned contracts.

## Python

- Python 3.12+ baseline; exact supported version pinned after Windows build test.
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
- No API keys or authorization secrets in frontend bundles.
- Avoid mock data in production dashboards; show unavailable state honestly.

## Native Windows code

- .NET helper has a narrow command surface and strict schemas.
- No arbitrary PowerShell command pass-through.
- No silent UAC elevation.
- Explicit process lifecycle and IPC authentication.
- Test Windows-specific behavior on a Windows runner/device.

## Dependencies and builds

- Pin direct and transitive dependencies in lock files.
- Prefer stable releases for critical runtime components.
- Review maintenance, license, security advisories and Windows wheel availability.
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
- Use correlation IDs across requests, agents, tasks and workers.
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