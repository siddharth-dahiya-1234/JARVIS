# JARVIS Security Threat Model

## 1. Assets to protect

- User documents, photos, source code and workspace data.
- Conversation and memory data.
- Email, calendar and cloud integration access tokens.
- AI provider keys and local service credentials.
- Browser profiles and authenticated sessions.
- OS settings and user account integrity.
- Smart-home devices and local network resources.
- Generated files and task execution state.
- Audit records and application update signing keys.

## 2. Trust boundaries

1. External model providers.
2. User interface / WebView.
3. Python backend.
4. Native Windows helper.
5. Browser pages and downloaded files.
6. Documents, email and other user-supplied content.
7. Code execution sandbox.
8. Local device/network integrations.
9. Third-party MCP servers and plugin services.

Treat everything outside the authorization core as untrusted, including model output.

## 3. Threats and required mitigations

| Threat | Example | Required mitigation |
|---|---|---|
| Prompt injection | Web page asks agent to exfiltrate files | Treat page as data; tool scopes and policy enforced outside model |
| Unauthorized tool invocation | Model invents a dangerous command | Registered-tool allowlist; schema validation; server-side authorization |
| Secret leakage | API key appears in logs or source | OS credential vault; redaction; secret scanning; no secrets in Git |
| Local API abuse | Other process calls localhost endpoint | Per-install secret, loopback only, origin/CSRF protections, authenticated IPC |
| WebView privilege abuse | Compromised UI requests native commands | Tauri least-privilege capabilities; backend authorization |
| Path traversal | File tool reads outside workspace | Canonicalize paths; directory allowlists; symlink/reparse-point checks |
| Destructive automation | Bulk file deletion | Dry-run, preview, explicit approval, trash/staging and backups |
| Browser session theft | Agent exports browser cookies | Isolated profiles; no cookie export; least privilege |
| Malicious download | Downloaded executable or archive attacks parser | Quarantine, type validation, size limits, no auto-execution |
| Unsafe code execution | Generated script accesses host files | Separate low-privilege sandbox, restricted mounts/network, time and resource limits |
| OAuth overreach | Integration asks excessive scopes | Least scopes, explicit connect/disconnect and token revocation |
| Replay/duplicate side effect | Task retries send duplicate email | Idempotency keys, operation state, verification before retry |
| Privilege escalation | Agent invokes admin PowerShell | No silent elevation; P5 disabled by default; UAC and user authentication |
| Data loss | Database or model update breaks user data | Versioned migrations, backup, restore tests, atomic updates |
| Supply-chain compromise | Malicious package/update | Pinned dependencies, lockfiles, review, signed updates, provenance |
| Privacy leakage | Telemetry uploads content | Local-first logs, opt-in telemetry, payload redaction and retention controls |
| Smart-home misuse | Unlock door or disable alarm | Device capability allowlist; sensitive actions strongly confirmed |

## 4. Permission classes

- P0: Public read-only information.
- P1: Scoped private read, only after the user connects/grants scope.
- P2: Reversible local change; configurable approval and preview for bulk operations.
- P3: External side effect; explicit approval by default.
- P4: Destructive/high-impact action; strong confirmation, preview and recoverability.
- P5: Privileged/security-sensitive operation; disabled by default and requires authenticated, narrowly scoped approval.

The backend policy engine evaluates tool ID, user/session, resource, arguments, permission class, current grants, approval state and risk. The model cannot change this policy.

## 5. Approval contract

Approval request must show:
- What action will happen.
- Exact target/resources.
- Relevant arguments or a safe summary.
- Whether the action is reversible.
- Expected external side effects.
- Expiry time.
- Approve, reject and cancel controls.

Approval is scoped to one operation and its exact arguments. Changing arguments invalidates the approval. No blanket approval for arbitrary future operations.

## 6. Data handling

- Secrets in Windows Credential Manager or DPAPI-backed storage.
- Database contains secret references/metadata, never raw API keys.
- Logs redact authorization headers, tokens, message bodies and sensitive file contents.
- Memory is inspectable, editable and deletable by the user.
- Retention and local data deletion are explicit.
- Backups are encrypted or stored in a user-selected protected location.
- Browser cookies and passwords are never extracted by the assistant.

## 7. Emergency controls

- Global stop halts eligible tasks and disables automated actions.
- Separate microphone mute and voice disable.
- Ability to revoke integration tokens.
- Ability to disable an agent/tool/provider independently.
- Safe mode starts UI and diagnostics without running automation.
- Recovery mode preserves audit logs and task state for investigation.

## 8. Security verification

Tests must prove:
- Denied tools remain denied even when model requests them.
- Prompt injection cannot grant scopes or approval.
- Path traversal and symlink escape are rejected.
- Untrusted downloads are not executed.
- Approval binds to exact action arguments.
- Credentials do not appear in logs, crash reports or Git history.
- Local API rejects unauthenticated calls.
- Worker sandbox cannot read forbidden paths or access network by default.
- External side effects are not blindly retried.
- Update signatures are verified.

This threat model must be revisited whenever a new tool, integration, worker, permission class or data flow is added.