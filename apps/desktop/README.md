# JARVIS Desktop

## Prerequisites
- Windows 10/11 64-bit
- Node.js 22 LTS
- Rust stable toolchain
- Microsoft C++ Build Tools
- WebView2 Runtime
- Python 3.12+

## Install frontend
```powershell
cd apps/desktop
npm install
npm --prefix frontend install
```

## Run backend
In a second terminal:
```powershell
cd apps/backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
$env:JARVIS_DATA_DIR = "..\..\data"
uvicorn jarvis.app:app --host 127.0.0.1 --port 8765
```

## Run desktop
From `apps/desktop`:
```powershell
npm run tauri dev
```

## Current limitations
The dashboard and backend health/task/provider status are the first vertical slice. Tauri currently has a minimal capability set. Native Windows automation, full session bootstrap, voice, agent execution and provider invocation are not yet implemented.
