# Provider credentials

Run from `apps/backend` after installing the package:

```powershell
python scripts/set_provider_key.py
```

The prompt uses hidden input and writes the key through Python keyring to the configured OS credential backend. Do not pass keys as command-line arguments, commit them, or paste them into issue reports.

For the API credential endpoint, set `JARVIS_LOCAL_TOKEN` in the local process environment and send it in the `X-Jarvis-Session` header. If the token is unset, credential API writes are locked. The desktop bootstrap will later provision a per-installation session securely.
