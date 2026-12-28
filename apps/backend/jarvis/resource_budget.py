from __future__ import annotations

import csv
import io
import shutil
import subprocess
from pathlib import Path
from time import monotonic
from typing import Any

import psutil


class ResourceBudget:
    """Privacy-safe resource snapshot and conservative task-admission guard."""

    def __init__(
        self,
        data_dir: Path,
        *,
        max_process_memory_mb: int = 4096,
        min_free_disk_mb: int = 2048,
        min_free_gpu_mb: int = 512,
        max_cpu_percent: float = 95.0,
    ) -> None:
        self.data_dir = data_dir
        self.max_process_memory_mb = max_process_memory_mb
        self.min_free_disk_mb = min_free_disk_mb
        self.min_free_gpu_mb = min_free_gpu_mb
        self.max_cpu_percent = max_cpu_percent
        self._cpu_pressure_since: float | None = None

    @staticmethod
    def _gpu_memory() -> dict[str, int] | None:
        executable = shutil.which("nvidia-smi")
        if not executable:
            return None
        try:
            result = subprocess.run(
                [
                    executable,
                    "--query-gpu=memory.free,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=1.5,
                check=True,
            )
            rows = list(csv.reader(io.StringIO(result.stdout)))
            if not rows:
                return None
            values = [(int(row[0].strip()), int(row[1].strip())) for row in rows if len(row) >= 2]
            if not values:
                return None
            return {
                "devices_reported": len(values),
                "minimum_free_mb": min(item[0] for item in values),
                "total_mb": sum(item[1] for item in values),
            }
        except (OSError, subprocess.SubprocessError, ValueError):
            return None

    def snapshot(self) -> dict[str, Any]:
        process = psutil.Process()
        memory = psutil.virtual_memory()
        disk_path = self.data_dir if self.data_dir.exists() else self.data_dir.parent
        disk = psutil.disk_usage(str(disk_path))
        cpu_percent = psutil.cpu_percent(interval=None)
        gpu = self._gpu_memory()
        return {
            "cpu": {"system_percent": round(cpu_percent, 1), "logical_cores": psutil.cpu_count()},
            "memory": {
                "process_rss_mb": round(process.memory_info().rss / 1048576, 1),
                "system_available_mb": round(memory.available / 1048576, 1),
                "system_total_mb": round(memory.total / 1048576, 1),
            },
            "disk": {
                "free_mb": round(disk.free / 1048576, 1),
                "total_mb": round(disk.total / 1048576, 1),
            },
            "gpu": gpu,
            "limits": {
                "max_process_memory_mb": self.max_process_memory_mb,
                "min_free_disk_mb": self.min_free_disk_mb,
                "min_free_gpu_mb": self.min_free_gpu_mb,
                "max_cpu_percent": self.max_cpu_percent,
            },
        }

    def admission(self) -> tuple[bool, str | None, dict[str, Any]]:
        snapshot = self.snapshot()
        process_memory = snapshot["memory"]["process_rss_mb"]
        free_disk = snapshot["disk"]["free_mb"]
        cpu = snapshot["cpu"]["system_percent"]
        gpu = snapshot["gpu"]
        if process_memory >= self.max_process_memory_mb:
            return False, "PROCESS_MEMORY_BUDGET_EXCEEDED", snapshot
        if free_disk < self.min_free_disk_mb:
            return False, "DISK_HEADROOM_TOO_LOW", snapshot
        if cpu >= self.max_cpu_percent:
            now = monotonic()
            if self._cpu_pressure_since is None:
                self._cpu_pressure_since = now
            elif now - self._cpu_pressure_since >= 15.0:
                return False, "CPU_PRESSURE_TOO_HIGH", snapshot
        else:
            self._cpu_pressure_since = None
        if gpu and gpu["minimum_free_mb"] < self.min_free_gpu_mb:
            return False, "GPU_MEMORY_HEADROOM_TOO_LOW", snapshot
        return True, None, snapshot
