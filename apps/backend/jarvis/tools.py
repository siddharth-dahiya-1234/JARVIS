from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from .security import AuthorizationService, PermissionClass, ToolPolicy


ToolHandler = Callable[[dict[str, Any]], Any | Awaitable[Any]]


@dataclass(frozen=True)
class ToolDefinition:
    tool_id: str
    description: str
    permission: PermissionClass
    required_arguments: frozenset[str]
    allowed_arguments: frozenset[str]
    contract_version: str = "1.0.0"
    postcondition: Callable[[Any], bool] | None = None


class ToolRegistry:
    def __init__(self, authorization: AuthorizationService):
        self.authorization = authorization
        self._definitions: dict[str, ToolDefinition] = {}
        self._handlers: dict[str, ToolHandler] = {}

    def register(self, definition: ToolDefinition, handler: ToolHandler) -> None:
        if definition.permission >= PermissionClass.EXTERNAL_SIDE_EFFECT and definition.postcondition is None:
            raise ValueError("Side-effect tools must declare a verifiable postcondition.")
        if definition.tool_id in self._definitions:
            raise ValueError(f"Tool already registered: {definition.tool_id}")
        self._definitions[definition.tool_id] = definition
        self._handlers[definition.tool_id] = handler
        self.authorization.register(
            ToolPolicy(tool_id=definition.tool_id, permission=definition.permission)
        )

    def get_definition(self, tool_id: str) -> ToolDefinition | None:
        return self._definitions.get(tool_id)

    def requires_approval(self, tool_id: str) -> bool:
        definition = self._definitions.get(tool_id)
        if definition is None:
            raise KeyError("Tool is not registered.")
        return definition.permission >= PermissionClass.EXTERNAL_SIDE_EFFECT

    def list_tools(self) -> list[dict[str, str]]:
        return [
            {
                "tool_id": item.tool_id,
                "description": item.description,
                "permission": item.permission.name,
                "contract_version": item.contract_version,
            }
            for item in self._definitions.values()
        ]

    def validate_arguments(self, tool_id: str, arguments: dict[str, Any]) -> None:
        definition = self._definitions.get(tool_id)
        if definition is None:
            raise KeyError("Tool is not registered.")
        unknown = set(arguments) - definition.allowed_arguments
        missing = definition.required_arguments - set(arguments)
        if unknown or missing:
            raise ValueError("Tool arguments do not match the registered contract.")

    async def execute(
        self,
        tool_id: str,
        arguments: dict[str, Any],
        approved: bool = False,
    ) -> dict[str, Any]:
        definition = self._definitions.get(tool_id)
        handler = self._handlers.get(tool_id)
        if definition is None or handler is None:
            raise KeyError("Tool is not registered.")
        self.validate_arguments(tool_id, arguments)
        self.authorization.authorize(tool_id, approved=approved)
        result = handler(arguments)
        if hasattr(result, "__await__"):
            result = await result
        try:
            import json
            serialized = json.dumps(result, ensure_ascii=False)
            if len(serialized.encode("utf-8")) > 262144:
                raise RuntimeError("Tool result exceeds the 256 KiB response limit.")
        except (TypeError, ValueError) as exc:
            raise RuntimeError("Tool result is not JSON-serializable and cannot be verified.") from exc
        verified = definition.postcondition(result) if definition.postcondition else False
        if definition.postcondition and not verified:
            raise RuntimeError("Tool postcondition was not satisfied; success was not recorded.")
        return {
            "tool_id": tool_id,
            "result": result,
            "postcondition_verified": bool(verified),
        }


def register_builtin_tools(registry: ToolRegistry) -> None:
    registry.register(
        ToolDefinition(
            tool_id="system.get_time",
            description="Return the local machine's current UTC time.",
            permission=PermissionClass.PUBLIC_READ,
            required_arguments=frozenset(),
            allowed_arguments=frozenset(),
        ),
        lambda _: {"utc": datetime.now(UTC).isoformat()},
    )
