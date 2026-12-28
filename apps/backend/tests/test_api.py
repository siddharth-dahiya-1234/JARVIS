from fastapi.testclient import TestClient

from jarvis.app import app


def test_health_is_real_and_ready():
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "READY"
        assert any(item["service_id"] == "database" for item in body["services"])


def test_provider_registry_does_not_expose_credentials():
    with TestClient(app) as client:
        response = client.get("/api/v1/providers")
        assert response.status_code == 200
        body = response.json()
        assert "providers" in body
        assert all("api_key" not in provider for provider in body["providers"])


def test_task_persistence():
    with TestClient(app) as client:
        created = client.post("/api/v1/tasks", json={"goal": "Test persisted task"})
        assert created.status_code == 202
        task_id = created.json()["id"]
        fetched = client.get(f"/api/v1/tasks/{task_id}")
        assert fetched.status_code == 200
        assert fetched.json()["goal"] == "Test persisted task"


def test_credential_write_is_locked_without_session_token():
    with TestClient(app) as client:
        response = client.put(
            "/api/v1/providers/openai/credential",
            json={"api_key": "not-a-real-key"},
        )
        assert response.status_code == 503


def test_chat_endpoint_reports_missing_provider_key():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/chat",
            json={
                "provider": "openai",
                "messages": [{"role": "user", "content": "Hello"}],
            },
        )
        assert response.status_code in {200, 503}


def test_memory_create_search_and_delete():
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/memory",
            json={"category": "preference", "content": "Prefers concise explanations"},
        )
        assert created.status_code == 201
        memory_id = created.json()["id"]
        searched = client.post(
            "/api/v1/memory/search",
            json={"query": "concise explanations"},
        )
        assert searched.status_code == 200
        assert any(item["id"] == memory_id for item in searched.json()["memories"])
        deleted = client.delete(f"/api/v1/memory/{memory_id}")
        assert deleted.status_code == 200


def test_chat_persists_conversation_history(monkeypatch):
    async def fake_complete(provider, messages, model=None):
        assert messages[0]["role"] == "system"
        return {"provider": provider, "model": "test-model", "text": "Hello back.", "usage": {}}

    monkeypatch.setattr("jarvis.app.model_router.complete", fake_complete)
    with TestClient(app) as client:
        first = client.post(
            "/api/v1/chat",
            json={"provider": "openai", "messages": [{"role": "user", "content": "Hello"}]},
        )
        assert first.status_code == 200
        conversation_id = first.json()["conversation_id"]
        second = client.post(
            "/api/v1/chat",
            json={
                "conversation_id": conversation_id,
                "provider": "openai",
                "messages": [{"role": "user", "content": "Remember our conversation?"}],
            },
        )
        assert second.status_code == 200
        assert second.json()["conversation_id"] == conversation_id


def test_agent_catalog_and_builtin_tool_execution():
    with TestClient(app) as client:
        agents = client.get("/api/v1/agents")
        assert agents.status_code == 200
        assert any(item["agent_id"] == "research" for item in agents.json()["agents"])
        tools = client.get("/api/v1/tools")
        assert tools.status_code == 200
        result = client.post("/api/v1/tools/system.get_time/execute", json={"arguments": {}})
        assert result.status_code == 200
        assert "utc" in result.json()["result"]



def test_task_execution_runs_in_background_and_persists_result(monkeypatch):
    async def fake_complete(provider, messages, model=None):
        assert messages[-1]["content"] == "Summarise the latest project status"
        return {"provider": provider, "model": "test-model", "text": "Project is progressing.", "usage": {}}

    monkeypatch.setattr("jarvis.app.model_router.complete", fake_complete)
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/tasks",
            json={"goal": "Summarise the latest project status"},
        )
        task_id = created.json()["id"]
        started = client.post(
            f"/api/v1/tasks/{task_id}/execute",
            json={"provider": "openai"},
        )
        assert started.status_code == 202
        task = client.get(f"/api/v1/tasks/{task_id}").json()
        assert task["status"] == "COMPLETED"
        assert task["result"]["text"] == "Project is progressing."


def test_task_execution_rejects_unknown_task():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/tasks/does-not-exist/execute",
            json={"provider": "openai"},
        )
        assert response.status_code == 404


def test_task_execution_persists_provider_failure(monkeypatch):
    from jarvis.llm import ModelUnavailable

    async def unavailable(provider, messages, model=None):
        raise ModelUnavailable("OpenAI is not configured.")

    monkeypatch.setattr("jarvis.app.model_router.complete", unavailable)
    with TestClient(app) as client:
        created = client.post("/api/v1/tasks", json={"goal": "Run without credentials"})
        task_id = created.json()["id"]
        started = client.post(
            f"/api/v1/tasks/{task_id}/execute",
            json={"provider": "openai"},
        )
        assert started.status_code == 202
        task = client.get(f"/api/v1/tasks/{task_id}").json()
        assert task["status"] == "FAILED"
        assert "not configured" in task["result"]["error"]


def test_multi_agent_task_route_runs_and_exposes_steps(monkeypatch):
    async def fake_orchestrate(task_id, goal, provider, model=None):
        await __import__("jarvis.app", fromlist=["database"]).database.replace_task_steps(
            task_id,
            [{"agent_id": "research", "instruction": "Collect key facts"}],
        )
        steps = await __import__("jarvis.app", fromlist=["database"]).database.list_task_steps(task_id)
        await __import__("jarvis.app", fromlist=["database"]).database.update_task_step(
            steps[0]["id"], "COMPLETED", "Verified facts."
        )
        return {
            "provider": provider,
            "model": "test-model",
            "text": "A verified summary.",
            "agent_steps": [{"agent_id": "research", "result": "Verified facts."}],
            "usage": {},
        }

    monkeypatch.setattr("jarvis.app.orchestrator.run", fake_orchestrate)
    with TestClient(app) as client:
        created = client.post("/api/v1/tasks", json={"goal": "Research and summarize"})
        task_id = created.json()["id"]
        started = client.post(
            f"/api/v1/tasks/{task_id}/orchestrate",
            json={"provider": "openai"},
        )
        assert started.status_code == 202
        task = client.get(f"/api/v1/tasks/{task_id}").json()
        assert task["status"] == "COMPLETED"
        assert task["result"]["text"] == "A verified summary."
        steps = client.get(f"/api/v1/tasks/{task_id}/steps")
        assert steps.status_code == 200
        assert steps.json()["steps"][0]["status"] == "COMPLETED"
