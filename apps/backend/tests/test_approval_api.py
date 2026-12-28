from fastapi.testclient import TestClient

from jarvis.app import app, settings, tool_registry
from jarvis.security import PermissionClass
from jarvis.tools import ToolDefinition


def test_sensitive_tool_requires_approved_single_use_request(monkeypatch):
    monkeypatch.setattr(settings, "local_token", "test-local-session")
    tool_id = "test.approval_probe"
    tool_registry.register(
        ToolDefinition(
            tool_id=tool_id,
            description="Test-only external action.",
            permission=PermissionClass.EXTERNAL_SIDE_EFFECT,
            required_arguments=frozenset({"target"}),
            allowed_arguments=frozenset({"target"}),
            postcondition=lambda result: result.get("completed") is True,
        ),
        lambda arguments: {"completed": True, "target": arguments["target"]},
    )
    headers = {"X-Jarvis-Session": "test-local-session"}
    arguments = {"target": "demo"}

    with TestClient(app) as client:
        unauthenticated = client.post(
            f"/api/v1/tools/{tool_id}/execute",
            json={"arguments": arguments},
        )
        assert unauthenticated.status_code == 401

        denied = client.post(
            f"/api/v1/tools/{tool_id}/execute",
            headers=headers,
            json={"arguments": arguments},
        )
        assert denied.status_code == 403
        assert client.get("/api/v1/audit").status_code == 401
        assert client.get("/api/v1/approvals").status_code == 401

        invalid_request = client.post(
            "/api/v1/approvals",
            headers=headers,
            json={"tool_id": tool_id, "arguments": {"unexpected": "value"}},
        )
        assert invalid_request.status_code == 422

        created = client.post(
            "/api/v1/approvals",
            headers=headers,
            json={"tool_id": tool_id, "arguments": arguments},
        )
        assert created.status_code == 201
        approval_id = created.json()["id"]

        approved = client.post(
            f"/api/v1/approvals/{approval_id}/approve",
            headers=headers,
        )
        assert approved.status_code == 200
        assert approved.json()["status"] == "APPROVED"

        executed = client.post(
            f"/api/v1/tools/{tool_id}/execute",
            headers=headers,
            json={"arguments": arguments, "approval_id": approval_id},
        )
        assert executed.status_code == 200
        assert executed.json()["result"]["completed"] is True

        replayed = client.post(
            f"/api/v1/tools/{tool_id}/execute",
            headers=headers,
            json={"arguments": arguments, "approval_id": approval_id},
        )
        assert replayed.status_code == 403

        audit = client.get("/api/v1/audit", headers=headers)
        assert audit.status_code == 200
        actions = [event["action"] for event in audit.json()["events"]]
        assert "approval.create" in actions
        assert "approval.approve" in actions
        assert "approval.consume" in actions
