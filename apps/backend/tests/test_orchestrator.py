import pytest

from jarvis.agents import AgentRegistry
from jarvis.database import Database
from jarvis.orchestrator import AgentOrchestrator, OrchestrationError


class FakeRouter:
    def __init__(self):
        self.calls = 0

    async def complete(self, provider, messages, model=None):
        self.calls += 1
        if self.calls == 1:
            return {
                "provider": provider,
                "model": "test",
                "text": (
                    '{"steps":[{"agent_id":"research","instruction":"Find key facts"},'
                    '{"agent_id":"qa","instruction":"Check the findings"}]}'
                ),
                "usage": {},
            }
        if self.calls == 2:
            return {"provider": provider, "model": "test", "text": "Research findings.", "usage": {}}
        if self.calls == 3:
            return {"provider": provider, "model": "test", "text": "Quality checked.", "usage": {}}
        return {"provider": provider, "model": "test", "text": "Final answer.", "usage": {}}


@pytest.mark.asyncio
async def test_orchestrator_plans_delegates_and_persists_steps(tmp_path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        task = await database.create_task("Research a topic and verify the answer", 5)
        orchestrator = AgentOrchestrator(database, FakeRouter(), AgentRegistry())
        result = await orchestrator.run(task["id"], task["goal"], "openai")
        steps = await database.list_task_steps(task["id"])
        assert result["text"] == "Final answer."
        assert [step["agent_id"] for step in steps] == ["research", "qa"]
        assert all(step["status"] == "COMPLETED" for step in steps)
    finally:
        await database.close()


def test_orchestrator_rejects_invalid_plan():
    with pytest.raises(OrchestrationError):
        AgentOrchestrator._parse_plan('{"steps": []}')


def test_plan_parser_leaves_agent_catalog_validation_to_orchestrator():
    plan = AgentOrchestrator._parse_plan(
        '{"steps":[{"agent_id":"unknown","instruction":"Do something"}]}'
    )
    assert plan[0]["agent_id"] == "unknown"
