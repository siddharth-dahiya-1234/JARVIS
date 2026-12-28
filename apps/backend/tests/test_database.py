import sqlite3

import pytest

from jarvis.database import Database


@pytest.mark.asyncio
async def test_database_backup_is_atomic_and_integrity_checked(tmp_path):
    database = Database(tmp_path / "source.sqlite3")
    await database.connect()
    try:
        await database.create_memory(
            "test",
            "Backup should preserve this record",
            "test",
            1.0,
        )
        destination = tmp_path / "Backups" / "snapshot.sqlite3"
        result = await database.backup_to(destination)

        assert destination.is_file()
        assert result["integrity"] == "ok"
        assert result["size_bytes"] == destination.stat().st_size
        assert not destination.with_name(destination.name + ".partial").exists()

        backup = sqlite3.connect(destination)
        try:
            assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            row = backup.execute(
                "SELECT content FROM memories WHERE category = 'test'"
            ).fetchone()
            assert row[0] == "Backup should preserve this record"
        finally:
            backup.close()
    finally:
        await database.close()

@pytest.mark.asyncio
async def test_event_outbox_is_durable_ordered_and_acknowledged(tmp_path):
    path = tmp_path / "events.sqlite3"
    database = Database(path)
    await database.connect()
    try:
        first = await database.enqueue_event("task.created", {"task_id": "one"})
        second = await database.enqueue_event("task.started", {"task_id": "one"})
        pending = await database.list_pending_events()
        assert [event["event_id"] for event in pending] == [first, second]
        assert pending[0]["type"] == "task.created"
        assert pending[0]["payload"] == {"task_id": "one"}
        assert await database.mark_event_delivered(first) is True
        assert await database.mark_event_delivered(first) is False
        assert [event["event_id"] for event in await database.list_pending_events()] == [second]
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_event_outbox_rejects_oversized_payload(tmp_path):
    database = Database(tmp_path / "events.sqlite3")
    await database.connect()
    try:
        with pytest.raises(ValueError, match="64 KiB"):
            await database.enqueue_event("oversized", {"data": "x" * 70000})
    finally:
        await database.close()

@pytest.mark.asyncio
async def test_database_records_schema_version_and_rejects_newer_database(tmp_path):
    path = tmp_path / "versioned.sqlite3"
    database = Database(path)
    await database.connect()
    try:
        row = await database.connection.execute_fetchall("PRAGMA user_version")
        assert row[0][0] == 1
        versions = await database.connection.execute_fetchall(
            "SELECT version FROM schema_version ORDER BY version"
        )
        assert versions[-1][0] == 1
    finally:
        await database.close()

    newer_path = tmp_path / "newer.sqlite3"
    connection = sqlite3.connect(newer_path)
    connection.execute("PRAGMA user_version = 999")
    connection.close()
    incompatible = Database(newer_path)
    with pytest.raises(RuntimeError, match="newer than this JARVIS build supports"):
        await incompatible.connect()
    assert incompatible._connection is None

@pytest.mark.asyncio
async def test_versioned_migrations_are_idempotent_and_preserve_existing_data(tmp_path):
    path = tmp_path / "upgrade.sqlite3"
    first = Database(path)
    await first.connect()
    await first.create_memory("upgrade", "preserve me", "test", 1.0)
    await first.close()

    second = Database(path)
    await second.connect()
    try:
        row = await second.get_memory(
            (await second.search_memories("preserve me", limit=1))[0]["id"]
        )
        assert row is not None
        assert row["content"] == "preserve me"
        version = await second.connection.execute_fetchall("PRAGMA user_version")
        assert version[0][0] == 1
    finally:
        await second.close()

@pytest.mark.asyncio
async def test_task_admission_limit_is_enforced_inside_database(tmp_path):
    from jarvis.database import TaskQueueFullError

    database = Database(tmp_path / "queue.sqlite3")
    await database.connect()
    try:
        await database.create_task("first", 5, max_active=1)
        with pytest.raises(TaskQueueFullError):
            await database.create_task("second", 5, max_active=1)
        assert await database.count_active_tasks() == 1
    finally:
        await database.close()



@pytest.mark.asyncio
async def test_brain_migration_persists_summary_plan_dependencies_and_idempotency(tmp_path):
    import json

    database = Database(tmp_path / "brain-migration.sqlite3")
    await database.connect()
    try:
        task = await database.create_task("Run a dependency plan", 5)
        steps = await database.replace_task_steps(task["id"], [
            {
                "agent_id": "research",
                "instruction": "Collect facts",
                "depends_on": [],
                "budget_seconds": 45,
                "checkpoint": "Facts gathered",
            },
            {
                "agent_id": "qa",
                "instruction": "Check facts",
                "depends_on": ["facts"],
                "budget_seconds": 30,
                "checkpoint": "Review done",
            },
        ])
        assert steps[0]["depends_on"] == []
        assert steps[0]["budget_seconds"] == 45
        assert steps[1]["depends_on"] == ["facts"]

        conversation_id = await database.create_conversation()
        await database.save_conversation_summary(conversation_id, "Prior goals and decisions.", 8)
        summary = await database.get_conversation_summary(conversation_id)
        assert summary == {"summary": "Prior goals and decisions.", "message_count": 8}

        claimed = await database.begin_idempotent_action("retry-key-123", "hash-a")
        assert claimed is True
        assert await database.get_idempotent_action("retry-key-123", "hash-a") == {
            "status": "PENDING", "response": None
        }
        await database.complete_idempotent_action("retry-key-123", {"ok": True})
        assert await database.get_idempotent_action("retry-key-123", "hash-a") == {
            "status": "COMPLETED", "response": {"ok": True}
        }
        with pytest.raises(ValueError):
            await database.get_idempotent_action("retry-key-123", "hash-b")
    finally:
        await database.close()
