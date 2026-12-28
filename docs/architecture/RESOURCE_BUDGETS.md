# Runtime resource budgets

JARVIS applies admission and concurrency controls before work is accepted. Defaults are conservative and configurable through the `JARVIS_*` environment variables.

## Enforced limits

- Provider requests: sliding-window cap per provider, default 60 requests/minute.
- Public research requests: sliding-window cap, default 120 requests/minute.
- Provider/local inference, network fetches, CPU workers and task execution each use bounded concurrency semaphores.
- Durable task admission is atomic in SQLite and capped by `JARVIS_MAX_ACTIVE_TASKS`.
- The event outbox is bounded by `JARVIS_MAX_PENDING_EVENTS`; workspace hashing is bounded by `JARVIS_MAX_WORKSPACE_SCAN_BYTES`.
- Before task admission and voice transcription, JARVIS checks process RSS, system CPU pressure, free disk headroom and (when NVIDIA SMI is available) GPU memory headroom.

## Default resource thresholds

| Setting | Default | Behaviour |
|---|---:|---|
| `JARVIS_MAX_PROCESS_MEMORY_MB` | 4096 MB | Rejects new task/voice work at or above process RSS threshold |
| `JARVIS_MIN_FREE_DISK_MB` | 2048 MB | Rejects new task/voice work below free disk headroom |
| `JARVIS_MIN_FREE_GPU_MB` | 512 MB | Rejects work when NVIDIA reports less free VRAM; non-NVIDIA/unknown GPUs are reported as unavailable, not assumed |
| `JARVIS_MAX_CPU_PERCENT` | 95% | Pauses new task/voice admission only after system CPU remains above the threshold for 15 seconds |
| `JARVIS_MAX_PROVIDER_REQUESTS_PER_MINUTE` | 60 | Per-provider sliding-window cap |
| `JARVIS_MAX_NETWORK_REQUESTS_PER_MINUTE` | 120 | Public research sliding-window cap |

## Telemetry and privacy

The session-protected diagnostics export reports aggregate CPU, memory, disk and optional GPU-memory values, configured thresholds, current rate-window counts, HTTP metrics and bounded traces. It does not export host names, serial numbers, device identifiers, file paths, request bodies or credentials. GPU details are limited to device count and memory totals/free headroom.

Telemetry is process-local and sampled on demand. It is not a hard real-time scheduler, does not reserve VRAM, and cannot constrain GPU use by unrelated processes. CPU pressure is an admission signal rather than an OS-level CPU quota. Network limits currently cover JARVIS public research fetches; provider quotas cover model requests. Additional integration-specific quotas and worker memory isolation remain future work.
