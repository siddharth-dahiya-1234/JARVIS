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
