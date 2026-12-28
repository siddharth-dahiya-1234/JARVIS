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

The desktop UI keeps the token in React memory only. It is not persisted to localStorage, sessionStorage, SQLite, or the audit trail. Locking the console or closing the application clears the UI copy. Restarting the backend does not preserve the token unless its service environment is configured again.

## Approval semantics

- Approval requests are short-lived and bound to the exact tool ID and canonical argument payload.
- Approval is single-use and cannot be replayed for different arguments or another tool.
- Approving a request records consent; execution is a separate API operation.
- The current built-in tool catalogue contains only a safe time utility. No external-action tool is enabled by default.
- Audit records intentionally omit raw tool arguments and secret values.

Do not expose the backend port beyond loopback or share the local session token. The token is a local administrative credential, not an AI-provider API key.
