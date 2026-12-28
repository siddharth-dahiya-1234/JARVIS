import pytest

from jarvis.llm import ModelRouter, ModelUnavailable
from jarvis.security import CredentialVault


@pytest.mark.asyncio
async def test_openai_without_key_reports_not_configured(monkeypatch):
    vault = CredentialVault()
    monkeypatch.setattr(vault, "get_secret", lambda provider: None)
    router = ModelRouter(vault)
    with pytest.raises(ModelUnavailable, match="not configured"):
        await router.complete("openai", [{"role": "user", "content": "Hello"}])


@pytest.mark.asyncio
async def test_unknown_provider_is_rejected():
    router = ModelRouter(CredentialVault())
    with pytest.raises(ModelUnavailable, match="not supported"):
        await router.complete("unknown", [{"role": "user", "content": "Hello"}])

@pytest.mark.asyncio
async def test_model_router_enforces_global_provider_concurrency(monkeypatch):
    import asyncio

    from jarvis.llm import ModelRouter

    router = ModelRouter(vault=object(), max_concurrency=2)
    active = 0
    peak = 0

    async def fake_complete(provider, messages, model=None):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return {"provider": provider, "text": "ok"}

    monkeypatch.setattr(router, "_complete_unbounded", fake_complete)
    results = await asyncio.gather(
        *(router.complete("openai", [{"role": "user", "content": str(i)}]) for i in range(8))
    )
    assert len(results) == 8
    assert peak == 2



@pytest.mark.asyncio
async def test_model_router_retries_transient_failure_and_falls_back(monkeypatch):
    import httpx

    class Vault:
        def get_secret(self, provider):
            return "configured-test-key" if provider in {"openai", "google"} else None

    router = ModelRouter(Vault())
    calls = []

    async def fake_complete(provider, messages, model=None):
        calls.append(provider)
        if provider == "openai":
            raise httpx.ConnectError("temporary network failure")
        return {"provider": provider, "model": "fallback-model", "text": "recovered", "usage": {}}

    monkeypatch.setattr(router, "_complete_unbounded", fake_complete)
    result = await router.complete_resilient(
        "openai", [{"role": "user", "content": "retry safely"}],
        fallback_providers=["google"], max_retries=1,
    )
    assert calls == ["openai", "openai", "google"]
    assert result["fallback_used"] is True
    assert result["provider"] == "google"


def test_model_capability_registry_does_not_advertise_unimplemented_stream_or_tools():
    router = ModelRouter(CredentialVault())
    capabilities = router.capability_registry()
    assert capabilities
    assert all(item["supports_streaming"] is True for item in capabilities)
    assert all(item["supports_tools"] is False for item in capabilities)


@pytest.mark.asyncio
async def test_stream_router_falls_back_only_before_first_delta(monkeypatch):
    import httpx

    class Vault:
        def get_secret(self, provider):
            return "configured" if provider in {"openai", "google"} else None

    router = ModelRouter(Vault())
    async def fake_stream(provider, messages, model=None):
        if provider == "openai":
            raise httpx.ConnectError("before first delta")
        yield "hello"
        yield " world"

    monkeypatch.setattr(router, "_stream_provider", fake_stream)
    chunks = [
        item async for item in router.stream_resilient(
            "openai", [{"role": "user", "content": "hello"}], fallback_providers=["google"]
        )
    ]
    assert "".join(item["delta"] for item in chunks) == "hello world"
    assert chunks[0]["provider"] == "google"
    assert chunks[0]["fallback_used"] is True


@pytest.mark.asyncio
async def test_stream_router_does_not_switch_provider_after_partial_output(monkeypatch):
    import httpx

    class Vault:
        def get_secret(self, provider):
            return "configured" if provider in {"openai", "google"} else None

    router = ModelRouter(Vault())
    async def fake_stream(provider, messages, model=None):
        if provider == "openai":
            yield "partial"
            raise httpx.ReadError("connection dropped")
        yield "must-not-appear"

    monkeypatch.setattr(router, "_stream_provider", fake_stream)
    iterator = router.stream_resilient(
        "openai", [{"role": "user", "content": "hello"}], fallback_providers=["google"]
    )
    assert (await anext(iterator))["delta"] == "partial"
    with pytest.raises(ModelUnavailable, match="incomplete"):
        await anext(iterator)
