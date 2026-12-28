import pytest

from jarvis.security import AuthorizationService, PermissionClass
from jarvis.tools import ToolDefinition, ToolRegistry, register_builtin_tools


@pytest.mark.asyncio
async def test_builtin_time_tool_is_registered_and_executable():
    registry = ToolRegistry(AuthorizationService())
    register_builtin_tools(registry)
    result = await registry.execute("system.get_time", {})
    assert result["tool_id"] == "system.get_time"
    assert "utc" in result["result"]


@pytest.mark.asyncio
async def test_tool_rejects_unknown_arguments():
    registry = ToolRegistry(AuthorizationService())
    registry.register(
        ToolDefinition("test.echo", "Test", PermissionClass.PUBLIC_READ, frozenset({"value"}), frozenset({"value"})),
        lambda args: args["value"],
    )
    with pytest.raises(ValueError):
        await registry.execute("test.echo", {"value": "ok", "extra": "blocked"})


@pytest.mark.asyncio
async def test_external_side_effect_requires_approval():
    registry = ToolRegistry(AuthorizationService())
    registry.register(
        ToolDefinition("test.send", "Test", PermissionClass.EXTERNAL_SIDE_EFFECT, frozenset(), frozenset(), postcondition=lambda result: result.get("sent") is True),
        lambda _: {"sent": True},
    )
    with pytest.raises(PermissionError):
        await registry.execute("test.send", {})
    result = await registry.execute("test.send", {}, approved=True)
    assert result["result"]["sent"] is True
