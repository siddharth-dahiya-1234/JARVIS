# Desktop security console

The desktop Security Console uses the backend's local session token to read approval requests and audit events and to approve or reject pending requests.

## Configure the local session token

Set a high-entropy token in the environment of the backend process before starting it. In Windows PowerShell:

```powershell
$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$rng.Dispose()
$env:JARVIS_LOCAL_TOKEN = ([BitConverter]::ToString($bytes) -replace '-', '').ToLower()
```

Keep the generated value private. Start or restart the JARVIS backend from that same PowerShell session so it inherits the variable. Enter the value in the desktop Security Console to unlock it. If the backend runs as a Windows service, configure the variable in that service's environment instead and restart the service.

The desktop UI keeps the active token in React memory. If you select **Remember securely on this Windows device**, the Tauri native bridge stores it in Windows Credential Manager using the `JARVIS` / `local-session` credential entry. On later launches the console retrieves it from the native bridge and attempts to unlock the session. The token is not persisted to localStorage, sessionStorage, SQLite, or the audit trail. **Lock** clears the current UI session; **Forget device** removes the saved Windows credential. The backend still needs `JARVIS_LOCAL_TOKEN` in its own process environment; storing the desktop copy does not configure or restart the backend.

## Provider credential management

After unlocking the Security Console, the AI provider section can save or remove OpenAI, Anthropic and Google Gemini API keys. The backend stores these credentials through the operating-system keyring adapter and only returns configured/not-configured status. The console can run a user-triggered connection test for each provider; it sends a fixed prompt and returns model/latency metadata, never the API key. The entered key is cleared from the form after a successful save and is never written to the JARVIS SQLite database. Ollama is local and does not use this API-key form.

## Approval semantics

- Approval requests are short-lived and bound to the exact tool ID and canonical argument payload.
- Approval is single-use and cannot be replayed for different arguments or another tool.
- Approving a request records consent; execution is a separate API operation.
- The current built-in tool catalogue contains only a safe time utility. No external-action tool is enabled by default.
- Audit records intentionally omit raw tool arguments and secret values.

The local session now also protects private task, conversation, memory, agent, tool and voice-transcription APIs. The desktop app passes the unlocked session header to these routes. In production, protected APIs fail closed if `JARVIS_LOCAL_TOKEN` is not configured. The default `development` environment intentionally permits loopback development access without a token; set `JARVIS_ENV=production` when testing the production security boundary.

The console also provides an authenticated manual SQLite backup action. It uses SQLite's online backup API, writes a temporary file, checks `PRAGMA integrity_check`, and only then atomically publishes the backup under `data/Backups`. Restore/rollback is not yet implemented; keep independent copies of important data until restore tests and recovery tooling are available.

The unlocked console also provides read-only workspace file listing, filename search and text preview. The backend enforces the local session token and canonical workspace boundary for these routes. Browser requests carrying an Origin header are restricted to the configured Tauri and local development origins.

Do not expose the backend port beyond loopback or share the local session token. The token is a local administrative credential, not an AI-provider API key. Saved memory entries are not automatically sent to model providers; the chat panel has an explicit per-request opt-in. When enabled, up to five relevant saved entries are included as untrusted context in the selected provider request.


## Browser destination policy

The authenticated `POST /api/v1/browser/validate` endpoint is a validation-only boundary for future public-web research. It accepts HTTPS on port 443 only, rejects URL credentials and local/reserved hostnames, and resolves DNS names before checking every returned address. A hostname is rejected if any DNS answer is non-public. This endpoint does not make network requests to the submitted destination or retrieve page content.

Do not enable page fetching by simply adding an HTTP client after this check: the eventual transport must pin the validated DNS addresses through connection establishment, validate every redirect independently, disable environment proxy inheritance, enforce response-size and content-type limits, and prevent DNS rebinding. Until that transport exists, `fetch_enabled` remains false by design.
