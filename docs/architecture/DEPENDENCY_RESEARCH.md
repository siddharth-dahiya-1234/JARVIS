# Dependency and Provider Validation Checklist

The architecture intentionally distinguishes selected directions from dependencies that still need target-machine validation.

## Required evaluation fields

For every proposed package/provider, record:
- Official repository and documentation.
- Latest stable version and release date at evaluation time.
- License and commercial use conditions.
- Windows support and supported Python/.NET/Node versions.
- CPU/RAM/GPU requirements.
- Native dependencies and packaging implications.
- Maintenance activity and security history.
- API quotas, rate limits and pricing (for cloud providers).
- Authentication and data retention behavior.
- Offline/degraded behavior.
- Test evidence on the target PC.
- Lockfile and upgrade policy.

## Initial candidate matrix

| Area | Candidate | Must verify |
|---|---|---|
| Desktop shell | Tauri 2 | Windows WebView2, sidecar lifecycle, capability configuration, installer |
| Frontend | React + TypeScript | Node LTS compatibility, accessibility, bundle size |
| Backend | Python + FastAPI | Python wheel availability, shutdown and streaming behavior |
| Agents | OpenAI Agents SDK | Current stable version, model compatibility, tracing privacy, tool handoff |
| Realtime voice | OpenAI Realtime API | Current model/API availability, WebRTC/WebSocket transport, pricing and retention |
| Wake word | openWakeWord | License of runtime/model, threshold calibration, false-trigger tests |
| VAD | Silero VAD | License, CPU performance, sample rates |
| Offline STT | faster-whisper | CTranslate2 compatibility, model sizes, CPU/GPU performance |
| Offline TTS | Piper and alternatives | Maintained implementation, voice model licenses, quality |
| Windows UIA | Microsoft UI Automation | .NET target, control coverage, UI thread/process behavior |
| Browser | Playwright | Browser install size, profile isolation, download controls |
| Database | SQLite | WAL, backup API, FTS5 availability, migration strategy |
| Vector search | sqlite-vec / alternatives | Windows binaries, durability, filters, metadata and licensing |
| Secrets | Credential Manager / DPAPI | User context, roaming/recovery behavior, packaging |
| Observability | OpenTelemetry | Privacy, local exporter, overhead |
| Smart home | Home Assistant | Local network requirements, auth and state subscription |
| Installer | Tauri updater / MSIX | Signing, key custody, rollback and auto-update policy |

## Important validation note

Do not rely on benchmark claims from a package README without reproducing a representative test. In particular:
- Wake word needs actual microphone/room tests.
- Local AI needs the user's actual RAM, CPU and GPU/VRAM inventory.
- Windows automation needs real target applications.
- Voice latency needs measurement end-to-end, not only model inference time.
- All API providers need a graceful timeout and unavailable state.

## Target PC inventory

Fill in before selecting local model sizes:

- Windows edition/build:
- CPU:
- RAM:
- GPU and VRAM:
- Free storage:
- Microphone:
- Speaker/headset:
- Network:
- Python version:
- .NET SDK:
- Node.js version:
