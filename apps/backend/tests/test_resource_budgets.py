from types import SimpleNamespace

import pytest

from jarvis.rate_limit import RateLimitExceeded, SlidingWindowRateLimiter
from jarvis.resource_budget import ResourceBudget


@pytest.mark.asyncio
async def test_sliding_window_rate_limiter_blocks_and_recovers(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr("jarvis.rate_limit.monotonic", lambda: clock[0])
    limiter = SlidingWindowRateLimiter(limit=2, window_seconds=60)
    await limiter.acquire("provider")
    await limiter.acquire("provider")
    with pytest.raises(RateLimitExceeded):
        await limiter.acquire("provider")
    clock[0] = 161.0
    await limiter.acquire("provider")
    assert await limiter.snapshot() == {"provider": 1}


def test_resource_budget_blocks_low_disk_and_reports_no_sensitive_paths(monkeypatch, tmp_path):
    import jarvis.resource_budget as module

    monkeypatch.setattr(
        module.psutil,
        "Process",
        lambda: SimpleNamespace(memory_info=lambda: SimpleNamespace(rss=256 * 1048576)),
    )
    monkeypatch.setattr(
        module.psutil,
        "virtual_memory",
        lambda: SimpleNamespace(available=8 * 1048576, total=16 * 1048576),
    )
    monkeypatch.setattr(
        module.psutil,
        "disk_usage",
        lambda _path: SimpleNamespace(free=100 * 1048576, total=1000 * 1048576),
    )
    monkeypatch.setattr(module.psutil, "cpu_percent", lambda interval=None: 10.0)
    monkeypatch.setattr(module.psutil, "cpu_count", lambda: 8)
    monkeypatch.setattr(ResourceBudget, "_gpu_memory", staticmethod(lambda: None))

    budget = ResourceBudget(tmp_path, min_free_disk_mb=256)
    admitted, reason, snapshot = budget.admission()
    assert not admitted
    assert reason == "DISK_HEADROOM_TOO_LOW"
    assert "path" not in str(snapshot).lower()


def test_resource_budget_accepts_healthy_snapshot(monkeypatch, tmp_path):
    import jarvis.resource_budget as module

    monkeypatch.setattr(
        module.psutil,
        "Process",
        lambda: SimpleNamespace(memory_info=lambda: SimpleNamespace(rss=256 * 1048576)),
    )
    monkeypatch.setattr(
        module.psutil,
        "virtual_memory",
        lambda: SimpleNamespace(available=8 * 1048576, total=16 * 1048576),
    )
    monkeypatch.setattr(
        module.psutil,
        "disk_usage",
        lambda _path: SimpleNamespace(free=10000 * 1048576, total=20000 * 1048576),
    )
    monkeypatch.setattr(module.psutil, "cpu_percent", lambda interval=None: 10.0)
    monkeypatch.setattr(module.psutil, "cpu_count", lambda: 8)
    monkeypatch.setattr(ResourceBudget, "_gpu_memory", staticmethod(lambda: None))

    admitted, reason, _snapshot = ResourceBudget(tmp_path).admission()
    assert admitted
    assert reason is None


def test_cpu_pressure_must_be_sustained_before_admission_is_paused(monkeypatch, tmp_path):
    import jarvis.resource_budget as module

    clock = [100.0]
    monkeypatch.setattr(module, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        module.psutil,
        "Process",
        lambda: SimpleNamespace(memory_info=lambda: SimpleNamespace(rss=256 * 1048576)),
    )
    monkeypatch.setattr(
        module.psutil,
        "virtual_memory",
        lambda: SimpleNamespace(available=8 * 1048576, total=16 * 1048576),
    )
    monkeypatch.setattr(
        module.psutil,
        "disk_usage",
        lambda _path: SimpleNamespace(free=10000 * 1048576, total=20000 * 1048576),
    )
    monkeypatch.setattr(module.psutil, "cpu_percent", lambda interval=None: 99.0)
    monkeypatch.setattr(module.psutil, "cpu_count", lambda: 8)
    monkeypatch.setattr(ResourceBudget, "_gpu_memory", staticmethod(lambda: None))

    budget = ResourceBudget(tmp_path, max_cpu_percent=95)
    admitted, reason, _snapshot = budget.admission()
    assert admitted and reason is None
    clock[0] += 31.0
    admitted, reason, _snapshot = budget.admission()
    assert not admitted and reason == "CPU_PRESSURE_TOO_HIGH"
