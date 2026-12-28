from dataclasses import dataclass
from enum import IntEnum

import keyring
from keyring.errors import PasswordDeleteError


class PermissionClass(IntEnum):
    PUBLIC_READ = 0
    SCOPED_PRIVATE_READ = 1
    REVERSIBLE_LOCAL = 2
    EXTERNAL_SIDE_EFFECT = 3
    DESTRUCTIVE = 4
    PRIVILEGED = 5


@dataclass(frozen=True)
class ToolPolicy:
    tool_id: str
    permission: PermissionClass
    enabled: bool = True


class AuthorizationDenied(PermissionError):
    pass


class AuthorizationService:
    """Default-deny authorization. Models cannot modify this policy."""

    def __init__(self) -> None:
        self._policies: dict[str, ToolPolicy] = {}

    def register(self, policy: ToolPolicy) -> None:
        self._policies[policy.tool_id] = policy

    def authorize(self, tool_id: str, approved: bool = False) -> None:
        policy = self._policies.get(tool_id)
        if policy is None or not policy.enabled:
            raise AuthorizationDenied("Tool is not registered or enabled.")
        if policy.permission >= PermissionClass.EXTERNAL_SIDE_EFFECT and not approved:
            raise AuthorizationDenied("Explicit user approval is required.")
        if policy.permission == PermissionClass.PRIVILEGED and not approved:
            raise AuthorizationDenied("Authenticated privileged approval is required.")


class CredentialVault:
    """Uses the operating-system keyring backend; never stores secrets in SQLite."""

    SERVICE = "JARVIS"

    def set_secret(self, provider: str, secret: str) -> None:
        if not provider.strip() or not secret.strip():
            raise ValueError("Provider and secret are required.")
        keyring.set_password(self.SERVICE, provider.strip().lower(), secret.strip())

    def get_secret(self, provider: str) -> str | None:
        return keyring.get_password(self.SERVICE, provider.strip().lower())

    def delete_secret(self, provider: str) -> None:
        try:
            keyring.delete_password(self.SERVICE, provider.strip().lower())
        except PasswordDeleteError:
            pass

    def configured_providers(self) -> list[str]:
        # Keyring APIs intentionally do not enumerate credentials. Provider status
        # is queried against the known provider registry instead.
        return []
