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
