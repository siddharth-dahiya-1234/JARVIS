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

