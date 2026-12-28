from dataclasses import dataclass

from .security import CredentialVault


@dataclass(frozen=True)
class ProviderDefinition:
    provider_id: str
    display_name: str
    credential_required: bool
    default_model: str | None = None


PROVIDERS = (
    ProviderDefinition("openai", "OpenAI", True, "gpt-4.1"),
    ProviderDefinition("anthropic", "Anthropic", True, None),
    ProviderDefinition("google", "Google Gemini", True, None),
    ProviderDefinition("ollama", "Ollama (local)", False, None),
)


class ProviderRegistry:
    def __init__(self, vault: CredentialVault):
        self.vault = vault

    def status(self) -> list[dict]:
        output = []
        for provider in PROVIDERS:
            configured = bool(self.vault.get_secret(provider.provider_id)) if provider.credential_required else False
            if configured:
                state = "CONFIGURED"
            elif provider.provider_id == "ollama":
                state = "CHECK_REQUIRED"
            else:
                state = "NOT_CONFIGURED"
            output.append({
                "provider_id": provider.provider_id,
                "display_name": provider.display_name,
                "credential_required": provider.credential_required,
                "configured": configured,
                "state": state,
            })
        return output
