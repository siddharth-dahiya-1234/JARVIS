import platform
import time
from pathlib import Path

import psutil


def get_system_overview() -> dict:
    """Return a small, read-only system snapshot without exposing command lines or user paths."""
    memory = psutil.virtual_memory()
    root = Path.home().anchor or str(Path.home())
    disk = psutil.disk_usage(root)
    processes = []
    for process in psutil.process_iter(["pid", "name", "status", "memory_percent"]):
        try:
            item = process.info
            processes.append({
                "pid": int(item["pid"]),
                "name": str(item.get("name") or "Unknown")[:120],
                "status": str(item.get("status") or "unknown")[:40],
                "memory_percent": round(float(item.get("memory_percent") or 0.0), 2),
            })
        except (psutil.Error, OSError, TypeError, ValueError):
            continue
    processes.sort(key=lambda item: item["memory_percent"], reverse=True)
    boot_time = psutil.boot_time()
    return {
        "platform": platform.system(),
        "platform_release": platform.release(),
        "architecture": platform.machine(),
        "logical_cpu_count": psutil.cpu_count(logical=True) or 0,
        "cpu_percent": round(psutil.cpu_percent(interval=0.1), 1),
        "memory": {
            "total_bytes": int(memory.total),
            "used_bytes": int(memory.used),
            "percent": round(float(memory.percent), 1),
        },
        "disk": {
            "mount": root,
            "total_bytes": int(disk.total),
            "used_bytes": int(disk.used),
            "free_bytes": int(disk.free),
            "percent": round(float(disk.percent), 1),
        },
        "uptime_seconds": max(0, int(time.time() - boot_time)),
        "top_processes": processes[:10],
        "read_only": True,
    }
