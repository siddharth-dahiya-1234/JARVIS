import pytest

from jarvis.approvals import ApprovalError, ApprovalService
from jarvis.database import Database


@pytest.mark.asyncio
async def test_approval_is_bound_to_tool_and_exact_arguments(tmp_path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        approvals = ApprovalService(database)
        request = await approvals.create_request(
            "files.delete",
            {"path": "workspace/old.txt"},
        )
        await approvals.approve(request["id"])
        with pytest.raises(ApprovalError, match="arguments"):
            await approvals.consume(
                request["id"],
                "files.delete",
                {"path": "workspace/important.txt"},
            )
        with pytest.raises(ApprovalError, match="this tool"):
            await approvals.consume(
                request["id"],
                "files.rename",
                {"path": "workspace/old.txt"},
            )
        await approvals.consume(
            request["id"],
            "files.delete",
            {"path": "workspace/old.txt"},
        )
        with pytest.raises(ApprovalError, match="already been used"):
            await approvals.consume(
                request["id"],
                "files.delete",
                {"path": "workspace/old.txt"},
            )
        events = await database.list_audit_events()
        decisions = [event["decision"] for event in events]
        assert "DENIED_ARGUMENT_MISMATCH" in decisions
        assert "DENIED_TOOL_MISMATCH" in decisions
        assert "DENIED_REPLAY_OR_EXPIRED" in decisions
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_approval_cannot_authorize_a_different_tool(tmp_path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        approvals = ApprovalService(database)
        request = await approvals.create_request("mail.send", {"to": "user@example.com"})
        await approvals.approve(request["id"])
        with pytest.raises(ApprovalError, match="this tool"):
            await approvals.consume(
                request["id"],
                "calendar.delete",
                {"to": "user@example.com"},
            )
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_pending_approval_cannot_be_consumed(tmp_path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        approvals = ApprovalService(database)
        request = await approvals.create_request("mail.send", {"to": "user@example.com"})
        with pytest.raises(ApprovalError, match="already been used"):
            await approvals.consume(
                request["id"],
                "mail.send",
                {"to": "user@example.com"},
            )
    finally:
        await database.close()

@pytest.mark.asyncio
async def test_rejected_approval_cannot_be_consumed(tmp_path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        approvals = ApprovalService(database)
        request = await approvals.create_request("mail.send", {"to": "user@example.com"})
        rejected = await approvals.reject(request["id"])
        assert rejected["status"] == "REJECTED"
        events = await database.list_audit_events()
        assert events[0]["action"] == "approval.reject"
        with pytest.raises(ApprovalError):
            await approvals.consume(
                request["id"],
                "mail.send",
                {"to": "user@example.com"},
            )
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_expired_approval_is_marked_and_cannot_be_approved(tmp_path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        approvals = ApprovalService(database, ttl_seconds=-1)
        request = await approvals.create_request("mail.send", {"to": "user@example.com"})
        with pytest.raises(ApprovalError, match="expired"):
            await approvals.approve(request["id"])
        listed = await approvals.list_requests()
        assert listed[0]["status"] == "EXPIRED"
        events = await database.list_audit_events()
        assert events[0]["action"] == "approval.expire"
    finally:
        await database.close()

@pytest.mark.asyncio
async def test_approval_lifecycle_writes_redacted_audit_events(tmp_path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        approvals = ApprovalService(database)
        request = await approvals.create_request(
            "mail.send",
            {"to": "private@example.com", "body": "private message"},
        )
        await approvals.approve(request["id"])
        await approvals.consume(
            request["id"],
            "mail.send",
            {"to": "private@example.com", "body": "private message"},
        )
        events = await database.list_audit_events()
        assert [event["action"] for event in reversed(events)] == [
            "approval.create",
            "approval.approve",
            "approval.consume",
        ]
        assert all(event["resource"] == "mail.send" for event in events)
        assert all("private@example.com" not in str(event) for event in events)
        assert all("private message" not in str(event) for event in events)
    finally:
        await database.close()
