from pathlib import Path

from fastapi.testclient import TestClient

from jarvis.app import app, settings
from jarvis.files import WorkspaceFileService


def test_workspace_file_routes_require_local_session(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(settings, "local_token", "workspace-test-token")
    (tmp_path / "private.txt").write_text("private workspace content", encoding="utf-8")

    with TestClient(app) as client:
        client.app.state.files = WorkspaceFileService(tmp_path)

        unauthenticated = [
            client.get("/api/v1/files"),
            client.get("/api/v1/files/analysis"),
            client.post("/api/v1/files/search", json={"query": "private"}),
            client.get("/api/v1/files/content", params={"relative_path": "private.txt"}),
        ]
        assert all(response.status_code == 401 for response in unauthenticated)

        invalid_headers = {"X-Jarvis-Session": "wrong-token"}
        assert client.get("/api/v1/files", headers=invalid_headers).status_code == 401
        assert (
            client.post(
                "/api/v1/files/search",
                headers=invalid_headers,
                json={"query": "private"},
            ).status_code
            == 401
        )

        headers = {"X-Jarvis-Session": "workspace-test-token"}
        analysis = client.get("/api/v1/files/analysis", headers=headers)
        assert analysis.status_code == 200
        assert analysis.json()["scanned_files"] == 1
        assert analysis.json()["read_only"] is True

        listed = client.get("/api/v1/files", headers=headers)
        assert listed.status_code == 200
        assert listed.json()["files"][0]["name"] == "private.txt"

        searched = client.post(
            "/api/v1/files/search",
            headers=headers,
            json={"query": "private"},
        )
        assert searched.status_code == 200
        assert searched.json()["files"][0]["name"] == "private.txt"

        read = client.get(
            "/api/v1/files/content",
            headers=headers,
            params={"relative_path": "private.txt"},
        )
        assert read.status_code == 200
        assert read.json()["content"] == "private workspace content"


def test_workspace_file_routes_fail_closed_without_configured_token(monkeypatch):
    monkeypatch.setattr(settings, "local_token", None)
    monkeypatch.setattr(settings, "env", "production")
    with TestClient(app) as client:
        response = client.get("/api/v1/files")
        assert response.status_code == 503
