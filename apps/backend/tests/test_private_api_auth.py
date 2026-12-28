from fastapi.testclient import TestClient

from jarvis.app import app, settings


SESSION = "private-api-session-token-123456789"


def test_private_routes_require_session_when_configured(monkeypatch):
    monkeypatch.setattr(settings, "local_token", SESSION)
    monkeypatch.setattr(settings, "env", "production")
    with TestClient(app) as client:
        assert client.get("/api/v1/tasks").status_code == 401
        assert client.get("/api/v1/conversations").status_code == 401
        assert client.get("/api/v1/agents").status_code == 401
        assert client.get("/api/v1/tools").status_code == 401
        assert client.post("/api/v1/memory/search", json={"query": "private"}).status_code == 401
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/providers").status_code == 200


def test_private_routes_accept_valid_local_session(monkeypatch):
    monkeypatch.setattr(settings, "local_token", SESSION)
    monkeypatch.setattr(settings, "env", "production")
    headers = {"X-Jarvis-Session": SESSION}
    with TestClient(app) as client:
        task = client.post("/api/v1/tasks", headers=headers, json={"goal": "Protected task"})
        assert task.status_code == 202
        task_id = task.json()["id"]
        assert client.get("/api/v1/tasks", headers=headers).status_code == 200
        assert client.get(f"/api/v1/tasks/{task_id}", headers=headers).status_code == 200
        assert client.get("/api/v1/conversations", headers=headers).status_code == 200
        assert client.get("/api/v1/agents", headers=headers).status_code == 200
        assert client.get("/api/v1/tools", headers=headers).status_code == 200

        memory = client.post(
            "/api/v1/memory",
            headers=headers,
            json={"category": "test", "content": "Private memory content"},
        )
        assert memory.status_code == 201
        memory_id = memory.json()["id"]
        assert client.post(
            "/api/v1/memory/search",
            headers=headers,
            json={"query": "Private memory"},
        ).status_code == 200
        assert client.delete(f"/api/v1/memory/{memory_id}", headers=headers).status_code == 200


def test_production_fails_closed_without_local_session_configuration(monkeypatch):
    monkeypatch.setattr(settings, "local_token", None)
    monkeypatch.setattr(settings, "env", "production")
    with TestClient(app) as client:
        response = client.get("/api/v1/tasks")
        assert response.status_code == 503
        assert client.get("/api/v1/health").status_code == 200


def test_development_mode_allows_local_api_without_configured_session(monkeypatch):
    monkeypatch.setattr(settings, "local_token", None)
    monkeypatch.setattr(settings, "env", "development")
    with TestClient(app) as client:
        assert client.get("/api/v1/tasks").status_code == 200
        assert client.get("/api/v1/conversations").status_code == 200


def test_provider_connection_test_reports_latency_without_exposing_secrets(monkeypatch):
    from jarvis.app import model_router

    monkeypatch.setattr(settings, "local_token", SESSION)
    monkeypatch.setattr(settings, "env", "production")

    async def fake_complete(provider, messages, model=None):
        assert provider == "openai"
        assert messages[0]["content"] == "Reply with exactly: JARVIS connection verified."
        return {
            "provider": provider,
            "model": "test-model",
            "text": "JARVIS connection verified.",
            "usage": {"prompt_tokens": 10},
        }

    monkeypatch.setattr(model_router, "complete", fake_complete)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/providers/openai/test",
            headers={"X-Jarvis-Session": SESSION},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert body["model"] == "test-model"
        assert body["latency_ms"] >= 0
        assert "api_key" not in body
        assert "usage" not in body


def test_provider_connection_test_is_authenticated_and_validates_provider(monkeypatch):
    monkeypatch.setattr(settings, "local_token", SESSION)
    monkeypatch.setattr(settings, "env", "production")
    with TestClient(app) as client:
        denied = client.post("/api/v1/providers/openai/test")
        assert denied.status_code == 401
        unknown = client.post(
            "/api/v1/providers/unknown/test",
            headers={"X-Jarvis-Session": SESSION},
        )
        assert unknown.status_code == 404


def test_workspace_content_search_is_authenticated_and_returns_only_snippets(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "local_token", SESSION)
    monkeypatch.setattr(settings, "env", "production")
    monkeypatch.setattr(settings, "data_dir", tmp_path / "data")
    with TestClient(app) as client:
        workspace = settings.workspace_dir
        workspace.mkdir(parents=True, exist_ok=True)
        (workspace / "notes.md").write_text(
            "# Notes\nThe JARVIS voice pipeline uses local transcription.\n",
            encoding="utf-8",
        )
        denied = client.post(
            "/api/v1/files/search-content",
            json={"query": "voice pipeline"},
        )
        assert denied.status_code == 401

        response = client.post(
            "/api/v1/files/search-content",
            headers={"X-Jarvis-Session": SESSION},
            json={"query": "voice pipeline"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["search_scope"] == "bounded_utf8_text_files"
        assert body["matches"][0]["path"] == "notes.md"
        assert body["matches"][0]["line"] == 2
        assert "local transcription" in body["matches"][0]["snippet"]
        assert "content" not in body["matches"][0]


def test_database_backup_endpoint_requires_session_and_verifies_file(monkeypatch, tmp_path):
    import sqlite3

    monkeypatch.setattr(settings, "local_token", SESSION)
    monkeypatch.setattr(settings, "env", "production")
    monkeypatch.setattr(settings, "data_dir", tmp_path / "data")
    with TestClient(app) as client:
        denied = client.post("/api/v1/maintenance/backup")
        assert denied.status_code == 401

        response = client.post(
            "/api/v1/maintenance/backup",
            headers={"X-Jarvis-Session": SESSION},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["created"] is True
        assert body["integrity"] == "ok"
        backup_path = settings.data_dir / "Backups" / body["filename"]
        assert backup_path.is_file()
        backup = sqlite3.connect(backup_path)
        try:
            assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        finally:
            backup.close()



def test_browser_destination_validation_requires_session_and_blocks_local_targets(monkeypatch):
    monkeypatch.setattr(settings, "local_token", SESSION)
    monkeypatch.setattr(settings, "env", "production")
    with TestClient(app) as client:
        denied = client.post(
            "/api/v1/browser/validate",
            json={"url": "https://8.8.8.8/"},
        )
        assert denied.status_code == 401

        blocked = client.post(
            "/api/v1/browser/validate",
            headers={"X-Jarvis-Session": SESSION},
            json={"url": "https://127.0.0.1/"},
        )
        assert blocked.status_code == 422

        validated = client.post(
            "/api/v1/browser/validate",
            headers={"X-Jarvis-Session": SESSION},
            json={"url": "https://8.8.8.8/dns"},
        )
        assert validated.status_code == 200
        body = validated.json()
        assert body["resolved_addresses"] == ["8.8.8.8"]
        assert body["fetch_enabled"] is False
