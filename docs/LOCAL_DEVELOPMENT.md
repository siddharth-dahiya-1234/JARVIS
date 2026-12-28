# Local Windows development

This guide runs the JARVIS desktop shell and Python backend together from a Windows development checkout. The native desktop app starts the backend process, writes its stdout/stderr to a local log, and stops a backend process it owns when the app exits.

## Prerequisites

- Windows 10/11
- Python 3.12 (64-bit recommended for local speech models)
- Node.js 22 and npm
- Stable Rust toolchain
- Microsoft C++ Build Tools and WebView2 runtime for Tauri development

## Prepare the backend

From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".\apps\backend[dev,voice]"
```

Generate a local session token and configure the backend environment. The token protects provider credential changes, workspace file access, approvals and the audit API.

```powershell
$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$rng.Dispose()
$env:JARVIS_LOCAL_TOKEN = ([BitConverter]::ToString($bytes) -replace '-', '').ToLower()

$env:JARVIS_BACKEND_DIR = (Resolve-Path ".\apps\backend").Path
$env:JARVIS_PYTHON_EXECUTABLE = (Resolve-Path ".\.venv\Scripts\python.exe").Path
$env:JARVIS_DATA_DIR = Join-Path $env:LOCALAPPDATA "JARVIS\data"
$env:JARVIS_LOG_DIR = Join-Path $env:LOCALAPPDATA "JARVIS\logs"
```

Optional public-web search provider configuration:

```powershell
$env:JARVIS_BRAVE_SEARCH_API_KEY = "<your Brave Search API key>"
```

This enables query-based research in the desktop Research panel. The key is read from the process environment and is not written to SQLite settings exports. If it is absent, direct HTTPS page reading still works, but search-by-query reports that the provider is not configured. Never commit the key to the repository.

Keep this PowerShell session open. The desktop app's backend child process inherits these variables. The token must be entered into the Security Console; optionally save its desktop copy in Windows Credential Manager.

## Voice setup

The desktop chat panel includes push-to-talk recording. It records locally in the WebView, sends the recording to the loopback backend using the unlocked local session, and transcribes it with faster-whisper on the PC. The first transcription downloads the configured Whisper model; the default is `base`, which balances quality and CPU use. Model files are cached by faster-whisper and are not added to the repository.

Optional settings:

```powershell
$env:JARVIS_VOICE_MODEL = "base"       # tiny, base, small, medium, large-v3
$env:JARVIS_MAX_VOICE_UPLOAD_MB = "20"
```

The voice endpoint accepts WAV, MP3, M4A/MP4, WebM, OGG and FLAC recordings, caps upload size, requires the local session token and deletes its temporary upload after processing. Assistant responses can be read aloud using the Windows WebView's installed system voices. This is push-to-talk, not an always-listening wake-word system.

If voice dependencies are already installed without the optional extra, run:

```powershell
.\.venv\Scripts\python.exe -m pip install "faster-whisper>=1.1"
```

## Start the desktop app

In the same PowerShell session:

```powershell
Push-Location ".\apps\desktop\frontend"
npm install
npm run tauri:dev
Pop-Location
```

The native bridge starts `python -m uvicorn jarvis.app:app --host 127.0.0.1 --port 8765` from the configured backend directory. The backend log is written to `%LOCALAPPDATA%\JARVIS\logs\backend.log`. The app polls the real health endpoint and provides a Restart backend control.

If the backend is already listening on port 8765, JARVIS will use that service instead of starting a second copy. The desktop app only stops a process it started itself.

## Important packaging limitation

The development launcher can run from the source checkout. A distributable installer still needs a packaged backend executable and release-resource configuration. For a packaged backend, set `JARVIS_BACKEND_EXE` to the executable path or complete the future bundled-resource integration. Do not treat the current development launcher as a production installer.

## Data and logs

- Database and workspace are local under the configured data directory and its sibling `workspace` folder.
- Backend process logs are stored separately in the configured log directory.
- Provider API keys are stored through the operating-system credential vault, not in SQLite.
- Never commit `.env`, local tokens, databases, logs, workspace content or provider credentials.
