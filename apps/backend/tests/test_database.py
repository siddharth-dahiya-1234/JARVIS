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
        assert row[0][0] == 7
        versions = await database.connection.execute_fetchall(
            "SELECT version FROM schema_version ORDER BY version"
        )
        assert versions[-1][0] == 7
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
        assert version[0][0] == 7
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


@pytest.mark.asyncio
async def test_structured_memory_vector_rebuild_relations_supersede_and_delete(tmp_path):
    database = Database(tmp_path / "structured-memory.sqlite3")
    await database.connect()
    try:
        original = await database.create_memory(
            "preference",
            "Prefers concise explanations for technical subjects",
            "user",
            0.95,
            memory_type="preference",
            project_id="jarvis",
            provenance={"kind": "explicit_user_statement", "reference": "chat:42"},
            sensitivity="normal",
        )
        assert original["memory_type"] == "preference"
        assert original["project_id"] == "jarvis"
        assert original["provenance"]["reference"] == "chat:42"
        assert original["sensitivity"] == "normal"

        results = await database.search_relevant_memories("concise technical explanations", project_id="jarvis")
        assert results and results[0]["id"] == original["id"]
        assert results[0]["retrieval"]["vector_score"] > 0

        related = await database.create_memory(
            "project", "JARVIS is the active assistant project", "user", 1.0,
            memory_type="project", project_id="jarvis",
        )
        relation = await database.add_memory_relation(original["id"], related["id"], "supports")
        assert relation["relation_type"] == "supports"
        assert await database.get_memory_relations(original["id"])

        corrected = await database.create_memory(
            "preference", "Prefers detailed explanations for technical subjects",
            "user_correction", 1.0, memory_type="preference", project_id="jarvis",
            supersedes_id=original["id"],
        )
        assert corrected["supersedes_id"] == original["id"]
        assert (await database.get_memory(original["id"]))["status"] == "superseded"

        rebuilt = await database.rebuild_memory_indexes()
        assert rebuilt["indexed"] == 2
        assert await database.search_memories("detailed explanations", project_id="jarvis")

        exported = await database.export_memories("jarvis")
        assert any(item["id"] == corrected["id"] for item in exported["memories"])
        assert exported["relations"]

        assert await database.delete_memory(corrected["id"])
        assert not await database.get_memory(corrected["id"])
        async with database.connection.execute(
            "SELECT 1 FROM memory_vectors WHERE memory_id = ?", (corrected["id"],)
        ) as cursor:
            assert await cursor.fetchone() is None
        async with database.connection.execute(
            "SELECT 1 FROM memories_fts WHERE memory_id = ?", (corrected["id"],)
        ) as cursor:
            assert await cursor.fetchone() is None
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_memory_project_scope_expiry_and_delete_all(tmp_path):
    database = Database(tmp_path / "memory-scope.sqlite3")
    await database.connect()
    try:
        await database.create_memory("fact", "Project alpha secret", "user", 1.0, project_id="alpha")
        await database.create_memory("fact", "Project beta detail", "user", 1.0, project_id="beta")
        assert len(await database.list_memories(project_id="alpha")) == 1
        assert len(await database.search_relevant_memories("project detail", project_id="beta")) <= 1
        removed = await database.delete_all_memories(project_id="alpha")
        assert removed == 1
        assert len(await database.list_memories(project_id="alpha")) == 0
        assert len(await database.list_memories(project_id="beta")) == 1
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_memory_retrieval_is_project_scoped_and_excludes_sensitive(tmp_path):
    database = Database(tmp_path / "memory-privacy.sqlite3")
    await database.connect()
    try:
        await database.create_memory("fact", "Shared global project conventions", "user", 1.0)
        await database.create_memory("fact", "Alpha private design notes", "user", 1.0, project_id="alpha")
        await database.create_memory("fact", "Alpha sensitive access token details", "user", 1.0, project_id="alpha", sensitivity="sensitive")
        global_results = await database.search_relevant_memories("project conventions")
        assert all(item["project_id"] is None for item in global_results)
        alpha_results = await database.search_relevant_memories("design notes access token", project_id="alpha")
        assert all(item["sensitivity"] != "sensitive" for item in alpha_results)
        assert any(item["project_id"] == "alpha" for item in alpha_results)
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_deleting_source_conversation_deletes_derived_memory_and_indexes(tmp_path):
    database = Database(tmp_path / "memory-source-delete.sqlite3")
    await database.connect()
    try:
        conversation_id = await database.create_conversation("Source conversation")
        await database.add_message(conversation_id, "user", "Keep this only while source exists.")
        memory = await database.create_memory(
            "fact", "Derived from source conversation", "approved_ingestion", 0.9,
            provenance={
                "source_type": "conversation",
                "source_id": conversation_id,
                "approved_by_user": True,
            },
        )
        assert await database.delete_conversation(conversation_id)
        assert await database.get_memory(memory["id"]) is None
        async with database.connection.execute(
            "SELECT 1 FROM memory_vectors WHERE memory_id = ?", (memory["id"],)
        ) as cursor:
            assert await cursor.fetchone() is None
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_memory_conflict_detection_identifies_exact_duplicates(tmp_path):
    database = Database(tmp_path / "memory-deduplicate.sqlite3")
    await database.connect()
    try:
        await database.create_memory("preference", "Prefers concise technical answers", "user", 1.0)
        conflicts = await database.detect_memory_conflicts(
            "preference", "Prefers concise technical answers"
        )
        assert conflicts
        assert "exact duplicate" in conflicts[0]["reason"]
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_research_sessions_persist_sources_pages_and_reports(tmp_path):
    database = Database(tmp_path / "research.sqlite3")
    await database.connect()
    try:
        session = await database.create_research_session(
            "JARVIS local AI", "brave",
            [{"rank": 1, "title": "Source", "url": "https://example.com", "description": "A source"}],
        )
        assert session["status"] == "SEARCHED"
        assert len(session["sources"]) == 1
        source = session["sources"][0]
        saved = await database.save_research_source_page(
            session["id"], source["id"],
            {"content": "verified page text", "status_code": 200, "redirect_count": 1, "truncated": False},
        )
        assert saved["page_content"] == "verified page text"
        assert saved["page_status"] == 200
        assert saved["redirect_count"] == 1
        assert await database.save_research_report(session["id"], "Report with https://example.com citation.")
        listed = await database.list_research_sessions()
        assert listed[0]["id"] == session["id"]
        assert listed[0]["source_count"] == 1
        restored = await database.get_research_session(session["id"])
        assert restored["status"] == "REPORT_READY"
        assert restored["report_text"].startswith("Report with")
        assert restored["sources"][0]["page_content"] == "verified page text"
        assert await database.delete_research_session(session["id"])
        assert await database.get_research_session(session["id"]) is None
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_reminder_migration_persistence_and_timezone_fields(tmp_path):
    path = tmp_path / "reminders.sqlite3"
    first = Database(path)
    await first.connect()
    try:
        reminder = await first.create_reminder(
            "Review application", "Check build and test output",
            "2027-01-02T05:00:00+00:00", "Asia/Kolkata",
        )
        assert reminder["title"] == "Review application"
        assert reminder["timezone"] == "Asia/Kolkata"
        completed = await first.update_reminder(reminder["id"], {"completed": True})
        assert completed is not None
        assert completed["completed_at"] is not None
        assert await first.list_reminders() == []
        assert len(await first.list_reminders(include_completed=True)) == 1
    finally:
        await first.close()

    second = Database(path)
    await second.connect()
    try:
        restored = await second.get_reminder(reminder["id"])
        assert restored is not None
        assert restored["notes"] == "Check build and test output"
        assert restored["completed_at"] is not None
        version = await second.connection.execute_fetchall("PRAGMA user_version")
        assert version[0][0] == 7
    finally:
        await second.close()




@pytest.mark.asyncio
async def test_due_reminders_are_claimed_once_and_completed_reminders_are_ignored(tmp_path):
    database = Database(tmp_path / "reminder-delivery.sqlite3")
    await database.connect()
    try:
        due = await database.create_reminder("Due now", "", "2020-01-01T00:00:00+00:00", "UTC")
        await database.create_reminder("Future", "", "2099-01-01T00:00:00+00:00", "UTC")
        first = await database.claim_due_reminders("2026-12-28T00:00:00+00:00")
        assert [item["id"] for item in first] == [due["id"]]
        assert first[0]["notified_at"] == "2026-12-28T00:00:00+00:00"
        assert await database.claim_due_reminders("2026-12-28T00:00:15+00:00") == []
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_recurring_reminders_advance_in_local_timezone_and_snooze_resets_delivery(tmp_path):
    database = Database(tmp_path / "recurring-reminders.sqlite3")
    await database.connect()
    try:
        reminder = await database.create_reminder(
            "Daily standup", "", "2026-12-28T03:30:00+00:00", "Asia/Kolkata", "daily"
        )
        claimed = await database.claim_due_reminders("2026-12-28T04:00:00+00:00")
        assert len(claimed) == 1
        assert claimed[0]["id"] == reminder["id"]
        assert claimed[0]["due_at"] == "2026-12-28T03:30:00+00:00"
        stored = await database.get_reminder(reminder["id"])
        assert stored["due_at"] == "2026-12-29T03:30:00+00:00"
        assert stored["notified_at"] is None

        snoozed = await database.snooze_reminder(reminder["id"], "2026-12-28T04:15:00+00:00")
        assert snoozed["due_at"] == "2026-12-28T04:15:00+00:00"
        assert snoozed["notified_at"] is None
        assert await database.claim_due_reminders("2026-12-28T04:14:59+00:00") == []
        assert len(await database.claim_due_reminders("2026-12-28T04:15:00+00:00")) == 1
    finally:
        await database.close()


def test_weekday_and_monthly_recurrence_keep_local_clock_time():
    friday_to_monday = Database._next_reminder_occurrence(
        "2026-12-25T03:30:00+00:00", "Asia/Kolkata", "weekdays", "2026-12-25T04:00:00+00:00"
    )
    assert friday_to_monday == "2026-12-28T03:30:00+00:00"

    month_end = Database._next_reminder_occurrence(
        "2027-01-31T03:30:00+00:00", "Asia/Kolkata", "monthly", "2027-01-31T04:00:00+00:00"
    )
    assert month_end == "2027-02-28T03:30:00+00:00"


@pytest.mark.asyncio
async def test_rescheduling_a_claimed_reminder_resets_delivery_state(tmp_path):
    database = Database(tmp_path / "rescheduled-reminder.sqlite3")
    await database.connect()
    try:
        reminder = await database.create_reminder(
            "Move appointment", "", "2020-01-01T00:00:00+00:00", "UTC"
        )
        claimed = await database.claim_due_reminders("2026-12-28T00:00:00+00:00")
        assert len(claimed) == 1
        updated = await database.update_reminder(
            reminder["id"], {"due_at": "2027-01-01T00:00:00+00:00"}
        )
        assert updated["notified_at"] is None
        assert updated["due_at"] == "2027-01-01T00:00:00+00:00"
    finally:
        await database.close()
