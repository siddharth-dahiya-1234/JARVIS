# JARVIS Backend

## Requirements
- Windows 10/11 (64-bit)
- Python 3.12+
- A virtual environment

## Development

From this directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
$env:JARVIS_DATA_DIR = "..\..\data"
uvicorn jarvis.app:app --host 127.0.0.1 --port 8765 --reload
```

Open http://127.0.0.1:8765/docs for the local API documentation.

## API key storage

For credential writes through the API, configure a long random `JARVIS_LOCAL_TOKEN` locally and send it as `X-Jarvis-Session`. Without it, credential API writes are intentionally locked. The hidden-input CLI setup path does not need this API token.

Provider keys are written to the OS credential backend through Python keyring. They are not stored in SQLite or source files. Use the provider credential endpoint only over the local desktop session. Never put keys in GitHub, screenshots, logs or chat.

## Tests

```powershell
pip install -e ".[dev]"
pytest
ruff check .
```

This is the first backend vertical slice. Task creation is durable, but task execution/orchestration is not yet implemented. Provider credentials can be stored and status checked; model invocation is a later adapter milestone.
