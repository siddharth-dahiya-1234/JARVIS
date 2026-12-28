# Local Windows development

This guide runs the JARVIS Tauri desktop shell and its managed Python backend from a source checkout. The desktop shell starts the backend on loopback, records backend logs, and stops only the backend process it started.

## Supported development baseline

- Windows 11 25H2 (build 26200) or later, x64. Windows 10 and ARM64 are not qualified release targets.
- Python 3.14.11 (see `.python-version`).
- Node.js 26.15.1 and npm (see `.nvmrc`).
- Rust 1.101.0 stable (see `rust-toolchain.toml`).
- .NET SDK 10.0.405 (see `global.json`).
- Microsoft C++ Build Tools and the Microsoft Edge WebView2 Evergreen Runtime.
- `uv` for locked Python dependency installation.

Use the exact versions in the repository's version files. Open a new PowerShell terminal after installing or updating the toolchains.

## Install dependencies

Run from the repository root in PowerShell:

```powershell
uv sync --project apps/backend --locked --extra dev --extra ai --extra voice --extra pdf
Push-Location apps/desktop/frontend
npm ci
Pop-Location
```

The voice extra installs local faster-whisper dependencies and may require a substantial first-time model download when transcription is first used. If you want a smaller initial setup, omit `--extra voice`; push-to-talk transcription will remain unavailable until the extra is installed. The AI extra enables supported provider SDKs. Provider credentials are configured separately inside JARVIS.

## Configure a local session

Generate a fresh random session token for this PowerShell session. Do not commit it or paste it into source files.

```powershell
$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$rng.Dispose()
$env:JARVIS_LOCAL_TOKEN = ([BitConverter]::ToString($bytes) -replace '-', '').ToLower()

$env:JARVIS_BACKEND_DIR = (Resolve-Path ".\apps\backend").Path
$env:JARVIS_PYTHON_EXECUTABLE = (Resolve-Path ".\apps\backend\.venv\Scripts\python.exe").Path
$env:JARVIS_DATA_DIR = Join-Path $env:LOCALAPPDATA "JARVIS\data"
$env:JARVIS_LOG_DIR = Join-Path $env:LOCALAPPDATA "JARVIS\logs"
```

Keep this terminal open while running the desktop app; the backend child process inherits these environment variables. Enter the generated token in JARVIS's Security Console when prompted. The app stores local data under the configured data directory and logs under the configured log directory.

Optional query-based web research requires a Brave Search API key:

```powershell
$env:JARVIS_BRAVE_SEARCH_API_KEY = "<your Brave Search API key>"
```

Without this key, direct public HTTPS page reading remains available, but query-based search is not configured. Never commit the key.

## Run JARVIS in development

In the same PowerShell session, from the repository root:

```powershell
Push-Location apps/desktop/frontend
npm run tauri:dev
Pop-Location
```

The Tauri desktop shell starts the backend on `127.0.0.1:8765`. Backend logs are written to `%LOCALAPPDATA%\JARVIS\logs\backend.log`. If a backend is already listening on the port, the desktop app reuses it rather than starting a second copy. It only stops a process it owns.

For a frontend-only iteration, use `npm run dev` from `apps/desktop/frontend`; that does not provide the complete native desktop/backend lifecycle.

## Voice setup

Push-to-talk recording runs in the desktop WebView and submits a bounded audio upload to the authenticated loopback backend. The local faster-whisper model is downloaded on first use and cached outside the repository. The default model is `base`.

Optional environment settings:

```powershell
$env:JARVIS_VOICE_MODEL = "base"       # tiny, base, small, medium, large-v3
$env:JARVIS_MAX_VOICE_UPLOAD_MB = "20"
```

The current implementation is push-to-talk with system-voice playback, not an always-listening wake-word or barge-in system. If the voice extra was omitted during initial setup, install it with:

```powershell
uv sync --project apps/backend --locked --extra dev --extra ai --extra voice --extra pdf
```

## Build the Windows installer

On a supported Windows machine with all pinned toolchains installed, from the repository root:

```powershell
./scripts/build-backend.ps1
Push-Location apps/desktop/frontend
npm ci
npm run tauri:build
Pop-Location
```

The NSIS installer is emitted under `apps/desktop/src-tauri/target/release/bundle/nsis/`. The release workflow also runs `scripts/smoke-backend.ps1` against the packaged backend before building the installer. A successful CI artifact still needs clean-machine installation, launch, upgrade, uninstall and persistent-data acceptance before it can be called release-qualified.

## Data, credentials and logs

- SQLite database and workspace files live under the configured data directory and its sibling workspace folder.
- Backend logs are stored separately under the configured log directory.
- Provider API keys are stored through the operating-system credential vault, not in SQLite.
- Never commit local tokens, `.env` files, databases, logs, workspace content, model caches or provider credentials.
