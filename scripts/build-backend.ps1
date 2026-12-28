$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot
uv sync --project apps/backend --locked --no-dev --extra ai --extra voice --extra pdf --extra build
uv run --project apps/backend --locked --no-dev --extra ai --extra voice --extra pdf --extra build pyinstaller --noconfirm --clean --onefile --name JARVISBackend --distpath apps/backend/dist --workpath apps/backend/build --specpath apps/backend --paths apps/backend --collect-submodules jarvis --collect-all keyring --collect-all faster_whisper --collect-all ctranslate2 --collect-all av apps/backend/jarvis/launcher.py
if (-not (Test-Path "apps/backend/dist/JARVISBackend.exe")) { throw "Bundled backend executable was not produced." }
