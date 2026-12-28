import pytest
from fastapi.testclient import TestClient

from jarvis.app import app


def wait_for_task_completion(client, task_id: str):
    import time

    for _ in range(100):
        task = client.get(f"/api/v1/tasks/{task_id}").json()
        if task["status"] != "RUNNING":
            return task
        time.sleep(0.01)
    return client.get(f"/api/v1/tasks/{task_id}").json()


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


def test_credential_write_is_locked_without_session_token(monkeypatch):
    from jarvis.app import settings

    monkeypatch.setattr(settings, "env", "production")
    monkeypatch.setattr(settings, "local_token", None)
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

    monkeypatch.setattr("jarvis.app.model_router.complete_resilient", fake_complete)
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
    async def fake_respond(messages, provider, model=None, summary=None, memories=None):
        assert messages[-1]["content"] == "Summarise the project status"
        return {"provider": provider, "model": "test-model", "text": "Project is progressing.", "usage": {}, "verified": False}

    monkeypatch.setattr("jarvis.app.central_brain.respond", fake_respond)
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/tasks",
            json={"goal": "Summarise the project status"},
        )
        task_id = created.json()["id"]
        started = client.post(
            f"/api/v1/tasks/{task_id}/execute",
            json={"provider": "openai"},
        )
        assert started.status_code == 202
        task = wait_for_task_completion(client, task_id)
        assert task["status"] == "COMPLETED"
        assert task["result"]["text"] == "Project is progressing."

        duplicate = client.post(
            f"/api/v1/tasks/{task_id}/execute",
            json={"provider": "openai"},
        )
        assert duplicate.status_code == 409


def test_task_execution_rejects_unknown_task():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/tasks/does-not-exist/execute",
            json={"provider": "openai"},
        )
        assert response.status_code == 404


def test_task_execution_persists_provider_failure(monkeypatch):
    from jarvis.llm import ModelUnavailable

    async def unavailable(messages, provider, model=None, summary=None, memories=None):
        raise ModelUnavailable("OpenAI is not configured.")

    monkeypatch.setattr("jarvis.app.central_brain.respond", unavailable)
    with TestClient(app) as client:
        created = client.post("/api/v1/tasks", json={"goal": "Run without credentials"})
        task_id = created.json()["id"]
        started = client.post(
            f"/api/v1/tasks/{task_id}/execute",
            json={"provider": "openai"},
        )
        assert started.status_code == 202
        task = wait_for_task_completion(client, task_id)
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
            steps[0]["id"], "RUNNING"
        )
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
        task = wait_for_task_completion(client, task_id)
        assert task["status"] == "COMPLETED"
        assert task["result"]["text"] == "A verified summary."
        steps = client.get(f"/api/v1/tasks/{task_id}/steps")
        assert steps.status_code == 200
        assert steps.json()["steps"][0]["status"] == "COMPLETED"


def test_provider_credentials_can_be_saved_and_removed_with_local_session(monkeypatch):
    from jarvis.app import providers, settings

    saved = {}
    monkeypatch.setattr(settings, "local_token", "a" * 48)
    monkeypatch.setattr(providers.vault, "set_secret", lambda provider, secret: saved.__setitem__(provider, secret))
    monkeypatch.setattr(providers.vault, "delete_secret", lambda provider: saved.pop(provider, None))

    with TestClient(app) as client:
        headers = {"X-Jarvis-Session": "a" * 48}
        stored = client.put(
            "/api/v1/providers/openai/credential",
            headers=headers,
            json={"api_key": "test-provider-key-123"},
        )
        assert stored.status_code == 200
        assert stored.json()["configured"] is True
        assert saved["openai"] == "test-provider-key-123"

        removed = client.delete("/api/v1/providers/openai/credential", headers=headers)
        assert removed.status_code == 200
        assert removed.json()["configured"] is False
        assert "openai" not in saved


def test_provider_credentials_reject_invalid_or_wrong_session(monkeypatch):
    from jarvis.app import settings

    monkeypatch.setattr(settings, "local_token", "b" * 48)
    with TestClient(app) as client:
        invalid = client.put(
            "/api/v1/providers/openai/credential",
            headers={"X-Jarvis-Session": "b" * 48},
            json={"api_key": "short"},
        )
        assert invalid.status_code == 422

        denied = client.put(
            "/api/v1/providers/openai/credential",
            headers={"X-Jarvis-Session": "wrong"},
            json={"api_key": "test-provider-key-123"},
        )
        assert denied.status_code == 401


def test_service_registry_reports_unconfigured_capabilities(monkeypatch):
    monkeypatch.setattr("jarvis.app.voice_service.status", lambda: {"speech_to_text": "NOT_CONFIGURED"})
    with TestClient(app) as client:
        response = client.get("/api/v1/services")
        assert response.status_code == 200
        services = {item["service_id"]: item for item in response.json()["services"]}
        assert services["database"]["state"] == "READY"
        assert services["voice"]["state"] == "NOT_CONFIGURED"
        assert services["browser"]["state"] == "NOT_CONFIGURED"
        assert services["browser_research"]["state"] == "READY"
        assert services["productivity"]["state"] == "DEGRADED"
        assert services["productivity"]["reason_code"] == "LOCAL_REMINDERS_READY_CALENDAR_PENDING"
        assert services["documents"]["state"] in {"READY", "DEGRADED"}


def test_task_cannot_be_started_twice_after_completion(monkeypatch):
    async def fake_respond(messages, provider, model=None, summary=None, memories=None):
        return {"provider": provider, "model": "test-model", "text": "Finished.", "usage": {}, "verified": False}

    monkeypatch.setattr("jarvis.app.central_brain.respond", fake_respond)
    with TestClient(app) as client:
        created = client.post("/api/v1/tasks", json={"goal": "A simple one-shot task"})
        task_id = created.json()["id"]
        first = client.post(f"/api/v1/tasks/{task_id}/execute", json={"provider": "openai"})
        second = client.post(f"/api/v1/tasks/{task_id}/execute", json={"provider": "openai"})
        assert first.status_code == 202
        assert second.status_code == 409


def test_conversation_title_and_delete_lifecycle(monkeypatch):
    async def fake_complete(provider, messages, model=None):
        return {"provider": provider, "model": "test-model", "text": "Saved reply.", "usage": {}}

    monkeypatch.setattr("jarvis.app.model_router.complete_resilient", fake_complete)
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/chat",
            json={"provider": "openai", "messages": [{"role": "user", "content": "Plan my project milestones"}]},
        )
        assert created.status_code == 200
        conversation_id = created.json()["conversation_id"]

        conversations = client.get("/api/v1/conversations").json()["conversations"]
        selected = next(item for item in conversations if item["id"] == conversation_id)
        assert selected["title"] == "Plan my project milestones"

        messages = client.get(f"/api/v1/conversations/{conversation_id}/messages")
        assert messages.status_code == 200
        assert len(messages.json()["messages"]) == 2

        deleted = client.delete(f"/api/v1/conversations/{conversation_id}")
        assert deleted.status_code == 200
        missing = client.get(f"/api/v1/conversations/{conversation_id}/messages")
        assert missing.status_code == 404


def test_memory_can_be_corrected_and_search_index_is_refreshed():
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/memory",
            json={"category": "preference", "content": "Prefers blue interface"},
        )
        memory_id = created.json()["id"]

        updated = client.put(
            f"/api/v1/memory/{memory_id}",
            json={"category": "design", "content": "Prefers dark blue interface"},
        )
        assert updated.status_code == 200
        assert updated.json()["category"] == "design"
        assert updated.json()["content"] == "Prefers dark blue interface"

        old_search = client.post("/api/v1/memory/search", json={"query": "blue interface"})
        assert any(item["id"] == memory_id for item in old_search.json()["memories"])

        removed = client.delete(f"/api/v1/memory/{memory_id}")
        assert removed.status_code == 200
        missing = client.put(
            f"/api/v1/memory/{memory_id}",
            json={"category": "design", "content": "Updated again"},
        )
        assert missing.status_code == 404


def test_local_api_rejects_untrusted_browser_origins():
    with TestClient(app) as client:
        denied = client.get("/api/v1/health", headers={"Origin": "https://untrusted.example"})
        assert denied.status_code == 403
        allowed = client.get("/api/v1/health", headers={"Origin": "tauri://localhost"})
        assert allowed.status_code == 200


def test_workspace_api_requires_session_and_scopes_file_access(monkeypatch, tmp_path):
    from jarvis.app import settings

    monkeypatch.setattr(settings, "local_token", "workspace-session-token-123456789")
    monkeypatch.setattr(settings, "data_dir", tmp_path / "data")
    headers = {"X-Jarvis-Session": "workspace-session-token-123456789"}

    with TestClient(app) as client:
        workspace = settings.workspace_dir
        workspace.mkdir(parents=True, exist_ok=True)
        (workspace / "project-notes.txt").write_text("JARVIS workspace notes", encoding="utf-8")

        denied = client.get("/api/v1/files")
        assert denied.status_code == 401

        listed = client.get("/api/v1/files", headers=headers)
        assert listed.status_code == 200
        assert any(item["name"] == "project-notes.txt" for item in listed.json()["files"])

        searched = client.post(
            "/api/v1/files/search",
            headers=headers,
            json={"query": "project-notes"},
        )
        assert searched.status_code == 200
        assert searched.json()["files"][0]["name"] == "project-notes.txt"

        read = client.get(
            "/api/v1/files/content",
            headers=headers,
            params={"relative_path": "project-notes.txt"},
        )
        assert read.status_code == 200
        assert read.json()["content"] == "JARVIS workspace notes"

        escaped = client.get(
            "/api/v1/files/content",
            headers=headers,
            params={"relative_path": "../outside.txt"},
        )
        assert escaped.status_code == 403


def test_tauri_preflight_allows_provider_credential_put():
    with TestClient(app) as client:
        response = client.options(
            "/api/v1/providers/openai/credential",
            headers={
                "Origin": "tauri://localhost",
                "Access-Control-Request-Method": "PUT",
                "Access-Control-Request-Headers": "content-type,x-jarvis-session",
            },
        )
        assert response.status_code == 200
        assert "PUT" in response.headers.get("access-control-allow-methods", "")


def test_chat_includes_saved_memories_only_after_explicit_opt_in(monkeypatch):
    from jarvis.app import settings

    monkeypatch.setattr(settings, "local_token", None)
    monkeypatch.setattr(settings, "env", "development")
    observed = []

    async def fake_complete(provider, messages, model=None):
        observed.append("\n".join(item["content"] for item in messages if item["role"] == "system"))
        return {"provider": provider, "model": "test-model", "text": "Understood.", "usage": {}}

    monkeypatch.setattr("jarvis.app.model_router.complete_resilient", fake_complete)
    with TestClient(app) as client:
        memory = client.post(
            "/api/v1/memory",
            json={
                "category": f"test_preference_{__import__('uuid').uuid4().hex}",
                "content": f"Prefers concise technical explanation with examples [{__import__('uuid').uuid4().hex}]",
            },
        )
        assert memory.status_code == 201

        request = {
            "provider": "openai",
            "messages": [{"role": "user", "content": "Explain my preferred explanation style"}],
        }
        without_memory = client.post("/api/v1/chat", json=request)
        assert without_memory.status_code == 200
        assert "User-approved saved memory data" not in observed[-1]

        with_memory = client.post(
            "/api/v1/chat",
            json={**request, "include_memories": True},
        )
        assert with_memory.status_code == 200
        assert "User-approved saved memory data" in observed[-1]
        assert "concise technical explanation" in observed[-1]


@pytest.mark.asyncio
async def test_relevant_memory_search_ignores_stop_words_and_limits_results(tmp_path):
    from jarvis.database import Database

    database = Database(tmp_path / "memory-search.sqlite3")
    await database.connect()
    try:
        first = await database.create_memory(
            "test", "JARVIS voice uses local transcription", "test", 1.0
        )
        results = await database.search_relevant_memories(
            "please tell me about voice transcription", limit=1
        )
        assert results
        assert results[0]["id"] == first["id"]
        empty = await database.search_relevant_memories("the and for")
        assert empty == []
    finally:
        await database.close()



def test_browser_research_endpoint_requires_local_session(monkeypatch):
    from jarvis.app import settings

    monkeypatch.setattr(settings, "local_token", "research-session-token-123456")
    with TestClient(app) as client:
        denied = client.post(
            "/api/v1/browser/research", json={"url": "https://example.com"}
        )
        assert denied.status_code == 401


def test_browser_research_endpoint_returns_source_citation(monkeypatch):
    from jarvis.app import settings

    async def fake_research(url):
        return {
            "source_url": url,
            "status_code": 200,
            "title": "Verified page",
            "description": "Description",
            "content": "Readable text",
            "truncated": False,
            "redirect_count": 1,
        }

    monkeypatch.setattr(settings, "local_token", "research-session-token-123456")
    monkeypatch.setattr("jarvis.app.research_page", fake_research)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/browser/research",
            headers={"X-Jarvis-Session": "research-session-token-123456"},
            json={"url": "https://example.com"},
        )
        assert response.status_code == 200
        assert response.json()["source_url"] == "https://example.com"
        assert response.json()["title"] == "Verified page"



def test_browser_research_tool_is_registered_and_returns_citations(monkeypatch):
    async def fake_research(url):
        return {
            "source_url": url,
            "status_code": 200,
            "title": "Research result",
            "description": "Test description",
            "content": "Readable source text",
            "truncated": False,
            "redirect_count": 0,
        }

    monkeypatch.setattr("jarvis.app.research_page", fake_research)
    with TestClient(app) as client:
        tools = client.get("/api/v1/tools").json()["tools"]
        assert any(item["tool_id"] == "browser.research_page" for item in tools)
        response = client.post(
            "/api/v1/tools/browser.research_page/execute",
            json={"arguments": {"url": "https://example.com"}},
        )
        assert response.status_code == 200
        assert response.json()["result"]["source_url"] == "https://example.com"


def test_task_cancellation_endpoint_is_authenticated_and_terminal(monkeypatch):
    from jarvis.app import settings

    token = "task-cancellation-session-token-123456"
    monkeypatch.setattr(settings, "local_token", token)
    headers = {"X-Jarvis-Session": token}
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/tasks",
            headers=headers,
            json={"goal": "Cancel this queued task", "priority": 5},
        )
        assert created.status_code == 202
        task_id = created.json()["id"]

        denied = client.post(f"/api/v1/tasks/{task_id}/cancel")
        assert denied.status_code == 401

        cancelled = client.post(
            f"/api/v1/tasks/{task_id}/cancel",
            headers=headers,
        )
        assert cancelled.status_code == 200
        assert cancelled.json() == {"task_id": task_id, "status": "CANCELLED"}

        stored = client.get(f"/api/v1/tasks/{task_id}", headers=headers)
        assert stored.status_code == 200
        assert stored.json()["status"] == "CANCELLED"

        repeated = client.post(
            f"/api/v1/tasks/{task_id}/cancel",
            headers=headers,
        )
        assert repeated.status_code == 409


def test_running_task_can_be_cancelled_without_late_success(monkeypatch):
    import asyncio
    from jarvis.app import settings

    token = "running-task-cancel-session-token-123456"
    monkeypatch.setattr(settings, "local_token", token)

    async def slow_complete(provider, messages, model=None):
        await asyncio.sleep(30)
        return {"provider": provider, "model": "test", "text": "Late success", "usage": {}}

    monkeypatch.setattr("jarvis.app.model_router.complete", slow_complete)
    headers = {"X-Jarvis-Session": token}
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/tasks",
            headers=headers,
            json={"goal": "Cancel a running model request", "priority": 5},
        )
        task_id = created.json()["id"]
        started = client.post(
            f"/api/v1/tasks/{task_id}/execute",
            headers=headers,
            json={"provider": "openai"},
        )
        assert started.status_code == 202

        cancelled = client.post(
            f"/api/v1/tasks/{task_id}/cancel",
            headers=headers,
        )
        assert cancelled.status_code == 200
        stored = client.get(f"/api/v1/tasks/{task_id}", headers=headers).json()
        assert stored["status"] == "CANCELLED"
        assert stored["result"]["code"] == "CANCELLED"

def test_authenticated_websocket_delivers_durable_events(monkeypatch):
    from jarvis.app import settings

    token = "w" * 48
    monkeypatch.setattr(settings, "local_token", token)
    headers = {"X-Jarvis-Session": token}
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/tasks",
            headers=headers,
            json={"goal": "Create a durable task event"},
        )
        assert created.status_code == 202
        task_id = created.json()["id"]
        with client.websocket_connect("/api/v1/events") as websocket:
            websocket.send_json({"type": "auth", "token": token})
            ready = websocket.receive_json()
            assert ready["type"] == "connection.ready"
            matching_event = None
            for _ in range(100):
                event = websocket.receive_json()
                if event.get("type") == "task.created" and event.get("payload", {}).get("task_id") == task_id:
                    matching_event = event
                    break
            assert matching_event is not None
            assert matching_event["event_id"]


def test_websocket_rejects_invalid_session(monkeypatch):
    from starlette.websockets import WebSocketDisconnect

    from jarvis.app import settings

    monkeypatch.setattr(settings, "local_token", "x" * 48)
    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/api/v1/events") as websocket:
                websocket.send_json({"type": "auth", "token": "wrong"})
                websocket.receive_json()

def test_task_queue_rejects_work_beyond_configured_limit(monkeypatch):
    from jarvis.app import settings

    with TestClient(app) as client:
        existing = client.get("/api/v1/tasks").json()["tasks"]
        active_count = sum(task["status"] in {"QUEUED", "RUNNING"} for task in existing)
        monkeypatch.setattr(settings, "max_active_tasks", active_count + 1)
        first = client.post("/api/v1/tasks", json={"goal": "Queue slot one"})
        assert first.status_code == 202
        second = client.post("/api/v1/tasks", json={"goal": "Queue slot two"})
        assert second.status_code == 429
        assert "queue is full" in second.json()["detail"]

def test_service_registry_covers_systems_with_stable_reason_codes():
    with TestClient(app) as client:
        response = client.get("/api/v1/services")
        assert response.status_code == 200
        services = {item["service_id"]: item for item in response.json()["services"]}
        expected = {
            "memory", "multi_agent", "task_engine", "event_stream", "files_storage",
            "security_permissions", "desktop_interface", "multimodal", "coding_intelligence",
            "productivity", "communication", "entertainment", "live_information",
            "smart_home", "proactive_intelligence", "system_administration", "workflow_automation",
        }
        assert expected.issubset(services)
        assert all(services[name]["reason_code"] for name in expected)
        assert services["multimodal"]["state"] == "NOT_CONFIGURED"


def test_safe_diagnostics_and_metrics_require_session_and_exclude_secrets(monkeypatch):
    from jarvis.app import settings

    token = "d" * 48
    monkeypatch.setattr(settings, "local_token", token)
    with TestClient(app) as client:
        assert client.get("/api/v1/diagnostics").status_code == 401
        assert client.get("/api/v1/metrics").status_code == 401
        headers = {"X-Jarvis-Session": token}
        response = client.get("/api/v1/diagnostics", headers=headers)
        assert response.status_code == 200
        body = response.json()
        assert body["privacy"]["credentials_included"] is False
        assert body["privacy"]["request_bodies_included"] is False
        assert body["runtime_budgets"]["provider_concurrency"] >= 1
        metrics = client.get("/api/v1/metrics", headers=headers)
        assert metrics.status_code == 200
        assert "requests" in metrics.json()

def test_versioned_api_manifest_exposes_tool_contract_versions():
    with TestClient(app) as client:
        response = client.get("/api/v1/contracts")
        assert response.status_code == 200
        manifest = response.json()
        assert manifest["api_contract_version"] == "1.1.0"
        assert manifest["event_protocol_version"] == "1.0.0"
        assert manifest["database_schema_version"] == 7
        assert manifest["tools"]
        assert all(tool["contract_version"] == "1.0.0" for tool in manifest["tools"])

def test_safe_settings_can_be_updated_exported_and_imported(monkeypatch):
    from jarvis.app import settings

    token = "s" * 48
    monkeypatch.setattr(settings, "local_token", token)
    headers = {"X-Jarvis-Session": token}
    with TestClient(app) as client:
        initial = client.get("/api/v1/settings", headers=headers)
        assert initial.status_code == 200
        original = initial.json()
        changed = client.patch(
            "/api/v1/settings",
            headers=headers,
            json={"max_active_tasks": 7, "log_level": "WARNING"},
        )
        assert changed.status_code == 200
        assert changed.json()["max_active_tasks"] == 7
        assert changed.json()["log_level"] == "WARNING"

        exported = client.get("/api/v1/settings/export", headers=headers)
        assert exported.status_code == 200
        bundle = exported.json()
        assert bundle["schema_version"] == 1
        assert bundle["secrets_included"] is False
        assert "local_token" not in bundle["config"]

        imported = client.post(
            "/api/v1/settings/import",
            headers=headers,
            json={"schema_version": 1, "config": original},
        )
        assert imported.status_code == 200
        assert imported.json()["config"] == original

        invalid = client.patch(
            "/api/v1/settings",
            headers=headers,
            json={"max_active_tasks": 0},
        )
        assert invalid.status_code == 422
        unsupported = client.post(
            "/api/v1/settings/import",
            headers=headers,
            json={"schema_version": 2, "config": original},
        )
        assert unsupported.status_code == 422



def test_chat_idempotency_replays_response_without_duplicate_messages(monkeypatch):
    async def fake_complete(provider, messages, model=None):
        return {"provider": provider, "model": "test-model", "text": "Exactly once.", "usage": {"prompt_tokens": 12, "completion_tokens": 4}}

    monkeypatch.setattr("jarvis.app.model_router.complete_resilient", fake_complete)
    with TestClient(app) as client:
        payload = {
            "provider": "openai",
            "idempotency_key": "chat-retry-0001",
            "messages": [{"role": "user", "content": "Run this once"}],
        }
        first = client.post("/api/v1/chat", json=payload)
        assert first.status_code == 200
        second = client.post("/api/v1/chat", json=payload)
        assert second.status_code == 200
        assert second.json()["conversation_id"] == first.json()["conversation_id"]
        assert second.json()["text"] == "Exactly once."
        conversation_id = first.json()["conversation_id"]
        messages = client.get(f"/api/v1/conversations/{conversation_id}/messages")
        assert len(messages.json()["messages"]) == 2

        changed = {
            **payload,
            "messages": [{"role": "user", "content": "Different request"}],
        }
        conflict = client.post("/api/v1/chat", json=changed)
        assert conflict.status_code == 409


def test_brain_route_is_deterministic_and_never_executes_side_effects():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/brain/route",
            json={"text": "Send an email to the team"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["decision"]["intent"] == "tool"
        assert body["execution_policy"] == "approval_required"
        assert body["automatic_side_effects"] is False


def test_streaming_chat_emits_deltas_and_persists_only_completed_turn(monkeypatch):
    async def fake_stream(provider, messages, model=None):
        yield {"provider": provider, "model": "test-stream-model", "delta": "Hello ", "fallback_used": False}
        yield {"provider": provider, "model": "test-stream-model", "delta": "stream.", "fallback_used": False}

    monkeypatch.setattr("jarvis.app.model_router.stream_resilient", fake_stream)
    with TestClient(app) as client:
        payload = {
            "provider": "openai",
            "idempotency_key": f"stream-retry-{__import__('uuid').uuid4().hex}",
            "messages": [{"role": "user", "content": "Say hello"}],
        }
        response = client.post("/api/v1/chat/stream", json=payload)
        assert response.status_code == 200
        assert "event: delta" in response.text
        assert '"text": "Hello "' in response.text
        assert '"text": "stream."' in response.text
        assert "event: done" in response.text
        conversation_id = __import__("json").loads(
            next(line[6:] for line in response.text.splitlines() if line.startswith("data: ") and '"conversation_id"' in line)
        )["conversation_id"]
        messages = client.get(f"/api/v1/conversations/{conversation_id}/messages")
        assert len(messages.json()["messages"]) == 2

        replay = client.post("/api/v1/chat/stream", json=payload)
        assert replay.status_code == 200
        assert "event: done" in replay.text
        assert "Hello stream." in replay.text


def test_model_capability_registry_reports_real_adapter_features():
    with TestClient(app) as client:
        response = client.get("/api/v1/models")
        assert response.status_code == 200
        models = response.json()["models"]
        assert {item["provider_id"] for item in models} == {"openai", "anthropic", "google", "ollama"}
        assert all(item["supports_streaming"] for item in models)
        assert all(not item["supports_tools"] for item in models)
        assert all(not item["supports_vision"] for item in models)


def test_tool_execution_idempotency_replays_original_result():
    with TestClient(app) as client:
        payload = {"arguments": {}, "idempotency_key": "tool-retry-0001"}
        first = client.post("/api/v1/tools/system.get_time/execute", json=payload)
        second = client.post("/api/v1/tools/system.get_time/execute", json=payload)
        assert first.status_code == second.status_code == 200
        assert first.json() == second.json()
        changed = client.post(
            "/api/v1/tools/system.get_time/execute",
            json={"arguments": {"different": True}, "idempotency_key": "tool-retry-0001"},
        )
        assert changed.status_code == 409


def test_streaming_brain_rejects_unverified_action_claim_and_does_not_persist_turn(monkeypatch):
    async def unsafe_stream(provider, messages, model=None):
        yield {"provider": provider, "model": "test-model", "delta": "I have sent the email successfully.", "fallback_used": False}

    monkeypatch.setattr("jarvis.app.model_router.stream_resilient", unsafe_stream)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/chat/stream",
            json={"provider": "openai", "messages": [{"role": "user", "content": "Did you send it?"}]},
        )
        assert response.status_code == 200
        assert "unverified external-action" in response.text
        meta_line = next(line[6:] for line in response.text.splitlines() if line.startswith("data: ") and '"conversation_id"' in line)
        conversation_id = __import__("json").loads(meta_line)["conversation_id"]
        history = client.get(f"/api/v1/conversations/{conversation_id}/messages")
        assert history.json()["messages"] == []


def test_structured_memory_api_approval_export_rebuild_and_project_delete():
    with TestClient(app) as client:
        denied = client.post(
            "/api/v1/memory/ingest",
            json={
                "source_type": "file",
                "source_id": "notes.txt",
                "content": "A user supplied note",
                "approved": False,
            },
        )
        assert denied.status_code == 403

        ingested = client.post(
            "/api/v1/memory/ingest",
            json={
                "source_type": "file",
                "source_id": "notes.txt",
                "content": "A user-approved project decision",
                "approved": True,
                "project_id": "project-alpha",
                "sensitivity": "private",
                "provenance": {"filename": "notes.txt"},
            },
        )
        assert ingested.status_code == 201
        assert ingested.json()["provenance"]["approved_by_user"] is True
        assert ingested.json()["project_id"] == "project-alpha"

        exported = client.get("/api/v1/memory/export?project_id=project-alpha")
        assert exported.status_code == 200
        assert any(item["id"] == ingested.json()["id"] for item in exported.json()["memories"])

        rebuilt = client.post("/api/v1/memory/index/rebuild")
        assert rebuilt.status_code == 200
        assert rebuilt.json()["indexed"] >= 1

        removed = client.delete("/api/v1/memory?project_id=project-alpha")
        assert removed.status_code == 200
        assert removed.json()["deleted"] >= 1
        listed = client.get("/api/v1/memory?project_id=project-alpha")
        assert listed.status_code == 200
        assert listed.json()["memories"] == []


def test_research_search_requires_session_and_returns_ranked_sources(monkeypatch):
    from jarvis import app as app_module

    async def fake_search(query, limit, api_key):
        assert query == "latest AI safety research"
        assert limit == 5
        assert api_key == "test-search-key"
        return {
            "query": query,
            "provider": "brave",
            "results": [{"rank": 1, "title": "Research", "url": "https://example.com/report", "description": "A report", "age": "1 day ago"}],
        }

    monkeypatch.setattr(app_module, "search_web", fake_search)
    monkeypatch.setattr(app_module.settings, "brave_search_api_key", type("Key", (), {"get_secret_value": lambda self: "test-search-key"})())
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/research/search",
            json={"query": "latest AI safety research", "limit": 5},
        )
        assert response.status_code == 200
        assert response.json()["provider"] == "brave"
        assert response.json()["results"][0]["url"] == "https://example.com/report"


def test_research_search_reports_unconfigured_provider(monkeypatch):
    from jarvis import app as app_module
    from jarvis.research import ResearchProviderUnavailable

    async def unavailable(*_args, **_kwargs):
        raise ResearchProviderUnavailable("Web search is not configured.")

    monkeypatch.setattr(app_module, "search_web", unavailable)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/research/search",
            json={"query": "a topic"},
        )
        assert response.status_code == 503
        assert "not configured" in response.json()["detail"]


def test_agent_preferences_are_persisted_and_core_agents_cannot_be_disabled():
    with TestClient(app) as client:
        listed = client.get("/api/v1/agents")
        assert listed.status_code == 200
        agents = {item["agent_id"]: item for item in listed.json()["agents"]}
        assert agents["research"]["enabled"] is True

        disabled = client.patch("/api/v1/agents/research", json={"enabled": False})
        assert disabled.status_code == 200
        assert disabled.json()["enabled"] is False
        after = {item["agent_id"]: item for item in client.get("/api/v1/agents").json()["agents"]}
        assert after["research"]["enabled"] is False
        assert after["research"]["implementation_state"] == "TOOLS_ASSIGNED"

        protected = client.patch("/api/v1/agents/main", json={"enabled": False})
        assert protected.status_code == 409
        unknown = client.patch("/api/v1/agents/not-a-real-agent", json={"enabled": False})
        assert unknown.status_code == 404

    # Preferences are loaded again during backend startup, not held only in memory.
    with TestClient(app) as restarted_client:
        after_restart = {item["agent_id"]: item for item in restarted_client.get("/api/v1/agents").json()["agents"]}
        assert after_restart["research"]["enabled"] is False


def test_agent_tool_scope_uses_assigned_tools_and_shared_authorization():
    with TestClient(app) as client:
        allowed = client.post(
            "/api/v1/agents/main/tools/system.get_time/execute",
            json={"arguments": {}},
        )
        assert allowed.status_code == 200
        assert allowed.json()["tool_id"] == "system.get_time"
        assert allowed.json()["result"]["utc"]

        workspace_list = client.post(
            "/api/v1/agents/system/tools/workspace.list/execute",
            json={"arguments": {"limit": 5}},
        )
        assert workspace_list.status_code == 200
        assert isinstance(workspace_list.json()["result"]["files"], list)

        denied = client.post(
            "/api/v1/agents/vision/tools/workspace.list/execute",
            json={"arguments": {}},
        )
        assert denied.status_code == 403


def test_csv_analysis_api_requires_session_and_returns_bounded_summary(monkeypatch):
    from jarvis import app as app_module

    monkeypatch.setattr(app_module.settings, "local_token", "csv-test-token")
    with TestClient(app) as client:
        unauthenticated = client.post(
            "/api/v1/files/analyze-csv",
            json={"path": "sales.csv"},
        )
        assert unauthenticated.status_code == 401

        app.state.files.root.mkdir(parents=True, exist_ok=True)
        (app.state.files.root / "sales.csv").write_text(
            "amount,area\n100,North\n200,South\n", encoding="utf-8"
        )
        response = client.post(
            "/api/v1/files/analyze-csv",
            headers={"X-Jarvis-Session": "csv-test-token"},
            json={"path": "sales.csv", "max_rows": 100},
        )
        assert response.status_code == 200
        assert response.json()["row_count"] == 2
        assert response.json()["columns"][0]["kind"] == "numeric"


def test_data_analyst_agent_has_scoped_csv_analysis_tool():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/agents/data_analyst/tools/workspace.analyze_csv/execute",
            json={"arguments": {"path": "sales.csv"}},
        )
        assert response.status_code == 200
        assert response.json()["result"]["read_only"] is True


def test_persistent_research_session_reads_sources_and_generates_cited_report(monkeypatch):
    from jarvis import app as app_module

    async def fake_search(query, limit, api_key):
        return {
            "query": query,
            "provider": "brave",
            "results": [{
                "rank": 1, "title": "Example report", "url": "https://example.com/report",
                "description": "A test source", "age": "today",
            }],
        }

    async def fake_page(url):
        assert url == "https://example.com/report"
        return {
            "source_url": url, "status_code": 200, "title": "Example report",
            "description": "A test source", "content": "Verified source text.",
            "truncated": False, "redirect_count": 0,
        }

    async def fake_complete(provider, messages, model):
        return {
            "text": "The report is based on the source. https://example.com/report",
            "provider": provider, "model": model or "test-model",
        }

    monkeypatch.setattr(app_module, "search_web", fake_search)
    monkeypatch.setattr(app_module, "_research_page_with_budget", fake_page)
    monkeypatch.setattr(app_module.model_router, "complete_resilient", fake_complete)
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/research/sessions",
            json={"query": "test research", "limit": 5},
        )
        assert created.status_code == 200
        session = created.json()
        assert session["query"] == "test research"
        assert len(session["sources"]) == 1
        source_id = session["sources"][0]["id"]

        read = client.post(
            f"/api/v1/research/sessions/{session['id']}/sources/{source_id}/read"
        )
        assert read.status_code == 200
        assert read.json()["source"]["page_content"] == "Verified source text."
        assert read.json()["source"]["resolved_url"] == "https://example.com/report"

        report = client.post(
            f"/api/v1/research/sessions/{session['id']}/report",
            json={"provider": "openai"},
        )
        assert report.status_code == 200
        assert "https://example.com/report" in report.json()["report"]

        restored = client.get(f"/api/v1/research/sessions/{session['id']}")
        assert restored.status_code == 200
        assert restored.json()["status"] == "REPORT_READY"
        assert restored.json()["sources"][0]["page_content"] == "Verified source text."
        assert restored.json()["report_text"] == report.json()["report"]

        removed = client.delete(f"/api/v1/research/sessions/{session['id']}")
        assert removed.status_code == 200
        assert client.get(f"/api/v1/research/sessions/{session['id']}").status_code == 404


def test_research_report_requires_a_fetched_source(monkeypatch):
    from jarvis import app as app_module

    async def fake_search(query, limit, api_key):
        return {"query": query, "provider": "brave", "results": []}

    monkeypatch.setattr(app_module, "search_web", fake_search)
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/research/sessions",
            json={"query": "test research", "limit": 1},
        )
        assert created.status_code == 200
        response = client.post(
            f"/api/v1/research/sessions/{created.json()['id']}/report",
            json={"provider": "openai"},
        )
        assert response.status_code == 409


def test_document_read_api_is_session_protected_and_reads_docx(monkeypatch):
    import zipfile
    from jarvis import app as app_module

    monkeypatch.setattr(app_module.settings, "local_token", "document-test-token")
    with TestClient(app) as client:
        app.state.files.root.mkdir(parents=True, exist_ok=True)
        document = app.state.files.root / "brief.docx"
        xml = (
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>Document API test</w:t></w:r></w:p></w:body></w:document>'
        )
        with zipfile.ZipFile(document, "w") as archive:
            archive.writestr("word/document.xml", xml)
        denied = client.post("/api/v1/files/read-document", json={"path": "brief.docx"})
        assert denied.status_code == 401
        response = client.post(
            "/api/v1/files/read-document",
            headers={"X-Jarvis-Session": "document-test-token"},
            json={"path": "brief.docx"},
        )
        assert response.status_code == 200
        assert response.json()["text"] == "Document API test"


def test_documents_agent_has_scoped_document_reader_tool():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/agents/documents/tools/workspace.read_document/execute",
            json={"arguments": {"path": "brief.docx"}},
        )
        assert response.status_code == 200
        assert response.json()["result"]["format"] == "docx"


def test_system_overview_api_and_agent_tool_are_read_only():
    with TestClient(app) as client:
        response = client.get("/api/v1/system/overview")
        assert response.status_code == 200
        data = response.json()
        assert data["read_only"] is True
        assert 0 <= data["cpu_percent"] <= 100
        assert data["memory"]["total_bytes"] > 0
        assert isinstance(data["top_processes"], list)

        tool = client.post(
            "/api/v1/agents/system/tools/system.get_overview/execute",
            json={"arguments": {}},
        )
        assert tool.status_code == 200
        assert tool.json()["result"]["read_only"] is True


def test_research_agent_search_tool_uses_configured_provider(monkeypatch):
    from jarvis import app as app_module

    async def fake_search(query, limit, api_key):
        return {"query": query, "provider": "brave", "results": [{"rank": 1, "title": "Test", "url": "https://example.com"}]}

    monkeypatch.setattr(app_module, "search_web", fake_search)
    monkeypatch.setattr(app_module.settings, "brave_search_api_key", None)
    with TestClient(app) as client:
        enabled = client.patch("/api/v1/agents/research", json={"enabled": True})
        assert enabled.status_code == 200
        response = client.post(
            "/api/v1/agents/research/tools/research.search_web/execute",
            json={"arguments": {"query": "test topic", "limit": 3}},
        )
        assert response.status_code == 200
        assert response.json()["result"]["results"][0]["url"] == "https://example.com"


def test_personal_agent_can_read_recent_task_statuses():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/agents/personal/tools/tasks.list/execute",
            json={"arguments": {"limit": 10}},
        )
        assert response.status_code == 200
        assert isinstance(response.json()["result"]["tasks"], list)


def test_coding_agent_file_creation_requires_single_use_approval(monkeypatch):
    from jarvis import app as app_module

    monkeypatch.setattr(app_module.settings, "local_token", "create-file-test-token")
    headers = {"X-Jarvis-Session": "create-file-test-token"}
    arguments = {"path": f"generated/hello-{__import__('uuid').uuid4().hex}.py", "content": "print('hello')\n"}
    with TestClient(app) as client:
        app.state.files.root.mkdir(parents=True, exist_ok=True)
        (app.state.files.root / "generated").mkdir(exist_ok=True)
        pending = client.post(
            "/api/v1/approvals",
            headers=headers,
            json={"tool_id": "workspace.create_text", "arguments": arguments},
        )
        assert pending.status_code == 201
        approval_id = pending.json()["id"]

        denied = client.post(
            "/api/v1/agents/coding/tools/workspace.create_text/execute",
            headers=headers,
            json={"arguments": arguments},
        )
        assert denied.status_code == 403

        approved = client.post(f"/api/v1/approvals/{approval_id}/approve", headers=headers)
        assert approved.status_code == 200
        executed = client.post(
            "/api/v1/agents/coding/tools/workspace.create_text/execute",
            headers=headers,
            json={"arguments": arguments, "approval_id": approval_id},
        )
        assert executed.status_code == 200
        assert executed.json()["result"]["verified"] is True
        assert (app.state.files.root / arguments["path"]).exists()


def test_reminders_api_is_session_protected_and_persists_due_time(monkeypatch):
    from jarvis import app as app_module
    monkeypatch.setattr(app_module.settings, "local_token", "reminder-test-token")
    payload = {
        "title": "Review JARVIS build",
        "due_at": "2027-01-02T10:30:00+05:30",
        "timezone": "Asia/Kolkata",
        "notes": "Check CI after the next change.",
        "recurrence": "weekly",
    }
    with TestClient(app) as client:
        denied = client.post("/api/v1/reminders", json=payload)
        assert denied.status_code == 401
        headers = {"X-Jarvis-Session": "reminder-test-token"}
        created = client.post("/api/v1/reminders", headers=headers, json=payload)
        assert created.status_code == 201, created.text
        item = created.json()
        assert item["title"] == payload["title"]
        assert item["timezone"] == "Asia/Kolkata"
        assert item["recurrence"] == "weekly"
        assert item["due_at"] == "2027-01-02T05:00:00+00:00"
        listed = client.get("/api/v1/reminders", headers=headers)
        assert listed.status_code == 200
        assert any(row["id"] == item["id"] for row in listed.json()["reminders"])
        completed = client.patch(
            f"/api/v1/reminders/{item['id']}",
            headers=headers,
            json={"completed": True},
        )
        assert completed.status_code == 200
        assert completed.json()["completed_at"] is not None
        deleted = client.delete(f"/api/v1/reminders/{item['id']}", headers=headers)
        assert deleted.status_code == 200


def test_reminder_rejects_naive_datetime(monkeypatch):
    from jarvis import app as app_module
    monkeypatch.setattr(app_module.settings, "local_token", "reminder-test-token")
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/reminders",
            headers={"X-Jarvis-Session": "reminder-test-token"},
            json={"title": "No timezone", "due_at": "2027-01-02T10:30:00", "timezone": "Asia/Kolkata"},
        )
        assert response.status_code == 422


def test_due_reminder_claim_endpoint_requires_session_and_claims_once(monkeypatch, tmp_path):
    from jarvis import app as app_module
    from jarvis.database import Database

    # Use an isolated database so this endpoint test cannot claim real user reminders.
    monkeypatch.setattr(app_module, "database", Database(tmp_path / "reminder-claims.sqlite3"))
    monkeypatch.setattr(app_module.settings, "local_token", "reminder-delivery-token")
    with TestClient(app) as client:
        denied = client.post("/api/v1/reminders/due/claim")
        assert denied.status_code == 401
        headers = {"X-Jarvis-Session": "reminder-delivery-token"}
        created = client.post("/api/v1/reminders", headers=headers, json={
            "title": "Past reminder",
            "due_at": "2020-01-01T00:00:00+00:00",
            "timezone": "UTC",
        })
        assert created.status_code == 201
        first = client.post("/api/v1/reminders/due/claim", headers=headers)
        assert first.status_code == 200
        assert [item["id"] for item in first.json()["reminders"]] == [created.json()["id"]]
        second = client.post("/api/v1/reminders/due/claim", headers=headers)
        assert second.status_code == 200
        assert second.json()["reminders"] == []


def test_reminder_snooze_requires_session_and_resets_due_delivery(monkeypatch):
    from jarvis import app as app_module
    monkeypatch.setattr(app_module.settings, "local_token", "reminder-snooze-token")
    with TestClient(app) as client:
        headers = {"X-Jarvis-Session": "reminder-snooze-token"}
        created = client.post("/api/v1/reminders", headers=headers, json={
            "title": "Snooze me", "due_at": "2020-01-01T00:00:00+00:00", "timezone": "UTC"
        })
        assert created.status_code == 201
        reminder_id = created.json()["id"]
        denied = client.post(f"/api/v1/reminders/{reminder_id}/snooze", json={"minutes": 10})
        assert denied.status_code == 401
        response = client.post(
            f"/api/v1/reminders/{reminder_id}/snooze",
            headers=headers, json={"minutes": 10}
        )
        assert response.status_code == 200
        assert response.json()["notified_at"] is None
        assert response.json()["due_at"] > "2020-01-01T00:00:00+00:00"


def test_live_weather_endpoint_is_session_protected_and_returns_provider_data(monkeypatch):
    from jarvis import app as app_module

    async def fake_weather(city):
        assert city == "Rohtak"
        return {
            "location": {"name": "Rohtak", "country": "India", "timezone": "Asia/Kolkata"},
            "current": {"temperature_c": 28.0, "humidity_percent": 40},
            "forecast": [],
            "provider": "Open-Meteo",
            "source": "https://open-meteo.com/",
        }

    monkeypatch.setattr(app_module.settings, "local_token", "weather-test-token")
    monkeypatch.setattr(app_module, "get_weather", fake_weather)
    with TestClient(app) as client:
        denied = client.get("/api/v1/live/weather", params={"city": "Rohtak"})
        assert denied.status_code == 401
        response = client.get(
            "/api/v1/live/weather",
            params={"city": "Rohtak"},
            headers={"X-Jarvis-Session": "weather-test-token"},
        )
        assert response.status_code == 200
        assert response.json()["provider"] == "Open-Meteo"
        assert response.json()["current"]["temperature_c"] == 28.0


def test_live_weather_rejects_invalid_city(monkeypatch):
    from jarvis import app as app_module
    monkeypatch.setattr(app_module.settings, "local_token", "weather-test-token")
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/live/weather",
            params={"city": " "},
            headers={"X-Jarvis-Session": "weather-test-token"},
        )
        assert response.status_code == 422


@pytest.mark.asyncio
async def test_agent_reminder_tool_preserves_recurrence(monkeypatch):
    from jarvis import app as app_module

    captured = {}

    async def fake_create_reminder(title, notes, due_at, timezone, recurrence):
        captured.update({
            "title": title,
            "notes": notes,
            "due_at": due_at,
            "timezone": timezone,
            "recurrence": recurrence,
        })
        return {"id": "reminder-agent-test", **captured}

    monkeypatch.setattr(app_module.database, "create_reminder", fake_create_reminder)
    result = await app_module._create_reminder_tool({
        "title": "Weekly review",
        "notes": "Review project progress.",
        "due_at": "2027-01-04T09:00:00+05:30",
        "timezone": "Asia/Kolkata",
        "recurrence": "weekly",
    })

    assert result["id"] == "reminder-agent-test"
    assert captured["recurrence"] == "weekly"
    assert captured["due_at"] == "2027-01-04T03:30:00+00:00"



@pytest.mark.asyncio
async def test_agent_reminder_tool_rejects_unsupported_recurrence():
    from jarvis import app as app_module

    with pytest.raises(ValueError, match="Unsupported reminder recurrence"):
        await app_module._create_reminder_tool({
            "title": "Invalid recurrence",
            "due_at": "2027-01-04T09:00:00+05:30",
            "timezone": "Asia/Kolkata",
            "recurrence": "every-other-tuesday",
        })


def test_reminders_reject_unknown_iana_time_zones_on_create_and_update(monkeypatch):
    from jarvis import app as app_module

    monkeypatch.setattr(app_module.settings, "local_token", "reminder-timezone-token")
    headers = {"X-Jarvis-Session": "reminder-timezone-token"}
    with TestClient(app) as client:
        invalid_create = client.post(
            "/api/v1/reminders",
            headers=headers,
            json={
                "title": "Invalid timezone",
                "due_at": "2027-01-02T10:30:00+05:30",
                "timezone": "Mars/Olympus_Mons",
                "recurrence": "daily",
            },
        )
        assert invalid_create.status_code == 422

        created = client.post(
            "/api/v1/reminders",
            headers=headers,
            json={
                "title": "Valid timezone",
                "due_at": "2027-01-02T10:30:00+05:30",
                "timezone": "Asia/Kolkata",
            },
        )
        assert created.status_code == 201, created.text
        invalid_update = client.patch(
            f"/api/v1/reminders/{created.json()['id']}",
            headers=headers,
            json={"timezone": "Mars/Olympus_Mons"},
        )
        assert invalid_update.status_code == 422
