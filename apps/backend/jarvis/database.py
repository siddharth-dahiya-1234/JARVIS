import calendar
import hashlib
import json
import math
import os
import re
import sqlite3
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from uuid import uuid4

import aiosqlite


SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT 'New conversation',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK(role IN ('system','user','assistant','tool')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    goal TEXT NOT NULL,
    status TEXT NOT NULL,
    priority INTEGER NOT NULL DEFAULT 5,
    result_json TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS audit_events (
    id TEXT PRIMARY KEY,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    resource TEXT NOT NULL,
    decision TEXT NOT NULL,
    correlation_id TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    tool_id TEXT NOT NULL,
    arguments_json TEXT NOT NULL,
    arguments_hash TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('PENDING','APPROVED','CONSUMED','EXPIRED','REJECTED')),
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS event_outbox (
    id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    delivered_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_event_outbox_pending ON event_outbox(delivered_at, created_at);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
    message_id UNINDEXED, conversation_id UNINDEXED, content
);
CREATE VIRTUAL TABLE IF NOT EXISTS tasks_fts USING fts5(
    task_id UNINDEXED, goal
);
CREATE TABLE IF NOT EXISTS task_steps (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    sequence INTEGER NOT NULL,
    agent_id TEXT NOT NULL,
    instruction TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'QUEUED',
    result_text TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(task_id, sequence)
);
CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    category TEXT NOT NULL DEFAULT 'general',
    content TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'user',
    confidence REAL NOT NULL DEFAULT 1.0 CHECK(confidence >= 0 AND confidence <= 1),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
    memory_id UNINDEXED, category UNINDEXED, content
);
"""

# Append-only migration registry. Each migration is applied once and recorded
# in both schema_version and SQLite PRAGMA user_version.
MIGRATIONS = (
    (1, "initial_schema", SCHEMA),
    (2, "brain_context_plans_and_idempotency", """
        ALTER TABLE conversations ADD COLUMN summary TEXT;
        ALTER TABLE conversations ADD COLUMN summary_updated_at TEXT;\n        ALTER TABLE conversations ADD COLUMN summary_message_count INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE task_steps ADD COLUMN depends_on_json TEXT NOT NULL DEFAULT '[]';
        ALTER TABLE task_steps ADD COLUMN budget_seconds INTEGER NOT NULL DEFAULT 60;
        ALTER TABLE task_steps ADD COLUMN checkpoint TEXT NOT NULL DEFAULT '';
        ALTER TABLE task_steps ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0;
        CREATE TABLE idempotency_records (
            idempotency_key TEXT PRIMARY KEY,
            request_hash TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('PENDING','COMPLETED')),
            response_json TEXT,
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX idx_idempotency_expiry ON idempotency_records(expires_at);
    """),
    (3, "structured_memory_vectors_and_retention", """
        ALTER TABLE memories ADD COLUMN memory_type TEXT NOT NULL DEFAULT 'fact';
        ALTER TABLE memories ADD COLUMN project_id TEXT;
        ALTER TABLE memories ADD COLUMN provenance_json TEXT NOT NULL DEFAULT '{}';
        ALTER TABLE memories ADD COLUMN sensitivity TEXT NOT NULL DEFAULT 'normal';
        ALTER TABLE memories ADD COLUMN expires_at TEXT;
        ALTER TABLE memories ADD COLUMN supersedes_id TEXT REFERENCES memories(id) ON DELETE SET NULL;
        ALTER TABLE memories ADD COLUMN status TEXT NOT NULL DEFAULT 'active';
        CREATE INDEX idx_memories_project ON memories(project_id, status);
        CREATE INDEX idx_memories_expiry ON memories(expires_at);
        CREATE TABLE memory_relations (
            id TEXT PRIMARY KEY,
            source_memory_id TEXT NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
            target_memory_id TEXT NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
            relation_type TEXT NOT NULL,
            provenance_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(source_memory_id, target_memory_id, relation_type)
        );
        CREATE INDEX idx_memory_relations_target ON memory_relations(target_memory_id);
        CREATE TABLE memory_vectors (
            memory_id TEXT PRIMARY KEY REFERENCES memories(id) ON DELETE CASCADE,
            encoder TEXT NOT NULL,
            dimensions INTEGER NOT NULL,
            vector_json TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            indexed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX idx_memory_vectors_encoder ON memory_vectors(encoder);
    """),
    (4, "persistent_research_sessions_and_sources", """
        CREATE TABLE research_sessions (
            id TEXT PRIMARY KEY,
            query TEXT NOT NULL,
            provider TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'SEARCHED' CHECK(status IN ('SEARCHED', 'REPORT_READY')),
            report_text TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE research_sources (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL REFERENCES research_sessions(id) ON DELETE CASCADE,
            rank INTEGER NOT NULL,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            age TEXT NOT NULL DEFAULT '',
            page_content TEXT,
            resolved_url TEXT,
            page_status INTEGER,
            redirect_count INTEGER,
            truncated INTEGER NOT NULL DEFAULT 0,
            fetched_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(session_id, url)
        );
        CREATE INDEX idx_research_sessions_updated ON research_sessions(updated_at);
        CREATE INDEX idx_research_sources_session ON research_sources(session_id, rank);
    """),
    (5, "local_reminders", """
        CREATE TABLE reminders (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            due_at TEXT NOT NULL,
            timezone TEXT NOT NULL,
            completed_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX idx_reminders_due ON reminders(completed_at, due_at);
    """),
    (6, "reminder_delivery_state", """
        ALTER TABLE reminders ADD COLUMN notified_at TEXT;
        CREATE INDEX idx_reminders_delivery ON reminders(completed_at, notified_at, due_at);
    """),
    (7, "reminder_recurrence", """
        ALTER TABLE reminders ADD COLUMN recurrence TEXT NOT NULL DEFAULT 'none'
            CHECK(recurrence IN ('none', 'daily', 'weekdays', 'weekly', 'monthly'));
    """),
)
LATEST_SCHEMA_VERSION = MIGRATIONS[-1][0]


class TaskQueueFullError(RuntimeError):
    """Raised when the configured durable task queue has no admission capacity."""


class Database:
    def __init__(self, path: Path):
        self.path = path
        self._connection: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = await aiosqlite.connect(self.path)
        self._connection.row_factory = aiosqlite.Row
        cursor = await self._connection.execute("PRAGMA user_version")
        version_row = await cursor.fetchone()
        current_version = int(version_row[0]) if version_row else 0
        if current_version > LATEST_SCHEMA_VERSION:
            await self._connection.close()
            self._connection = None
            raise RuntimeError(
                f"Database schema version {current_version} is newer than "
                f"this JARVIS build supports ({LATEST_SCHEMA_VERSION})."
            )

        await self._connection.execute("PRAGMA journal_mode=WAL")
        await self._connection.execute("PRAGMA foreign_keys=ON")
        for version, _name, migration_sql in MIGRATIONS:
            if version <= current_version:
                continue
            await self._connection.execute("BEGIN IMMEDIATE")
            try:
                for statement in migration_sql.split(";"):
                    statement = statement.strip()
                    if not statement or statement.upper().startswith("PRAGMA"):
                        continue
                    await self._connection.execute(statement)
                await self._connection.execute(
                    "INSERT OR IGNORE INTO schema_version(version) VALUES (?)",
                    (version,),
                )
                await self._connection.execute(f"PRAGMA user_version = {version}")
                await self._connection.commit()
            except Exception:
                await self._connection.rollback()
                await self._connection.close()
                self._connection = None
                raise

    async def close(self) -> None:
        if self._connection:
            await self._connection.close()
            self._connection = None

    async def backup_to(self, destination: Path) -> dict:
        """Create and integrity-check an atomic SQLite backup using the online backup API."""
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".partial")
        temporary.unlink(missing_ok=True)
        target = sqlite3.connect(temporary)
        try:
            await self.connection.backup(target)
            target.close()
            target = None
            verification = sqlite3.connect(temporary)
            try:
                check = verification.execute("PRAGMA integrity_check").fetchone()
                if not check or check[0] != "ok":
                    raise sqlite3.DatabaseError("Backup integrity check failed.")
            finally:
                verification.close()
            os.replace(temporary, destination)
        except Exception:
            if target is not None:
                target.close()
            temporary.unlink(missing_ok=True)
            raise
        return {
            "path": str(destination),
            "size_bytes": destination.stat().st_size,
            "integrity": "ok",
        }

    async def recover_interrupted_tasks(self) -> int:
        """Mark in-flight work as interrupted after an unclean backend shutdown."""
        interrupted_result = {
            "code": "INTERRUPTED_BY_RESTART",
            "error": (
                "The backend restarted while this task was running. "
                "Review the task and run it again."
            ),
        }
        result_json = json.dumps(interrupted_result)
        await self.connection.execute(
            "UPDATE task_steps SET status = CASE "
            "WHEN status = 'RUNNING' THEN 'FAILED' ELSE 'SKIPPED' END, "
            "result_text = CASE WHEN status = 'RUNNING' "
            "THEN 'Interrupted by backend restart.' "
            "ELSE 'Not started because the backend restarted.' END, "
            "updated_at = CURRENT_TIMESTAMP "
            "WHERE task_id IN (SELECT id FROM tasks WHERE status = 'RUNNING') "
            "AND status IN ('RUNNING', 'QUEUED')"
        )
        cursor = await self.connection.execute(
            "UPDATE tasks SET status = 'FAILED', result_json = ?, "
            "updated_at = CURRENT_TIMESTAMP WHERE status = 'RUNNING'",
            (result_json,),
        )
        await self.connection.commit()
        return cursor.rowcount

    @property
    def connection(self) -> aiosqlite.Connection:
        if self._connection is None:
            raise RuntimeError("Database is not connected")
        return self._connection

    async def record_audit_event(
        self,
        actor: str,
        action: str,
        resource: str,
        decision: str,
        correlation_id: str | None = None,
    ) -> None:
        await self.connection.execute(
            "INSERT INTO audit_events(id, actor, action, resource, decision, correlation_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (str(uuid4()), actor, action, resource, decision, correlation_id),
        )
        await self.connection.commit()

    async def list_audit_events(self, limit: int = 100) -> list[dict]:
        async with self.connection.execute(
            "SELECT id, actor, action, resource, decision, correlation_id, created_at "
            "FROM audit_events ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (limit,),
        ) as cursor:
            rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def enqueue_event(
        self, event_type: str, payload: dict, max_pending: int = 5000
    ) -> str:
        """Persist a bounded event before it is exposed to connected desktop clients."""
        if not event_type or len(event_type) > 120:
            raise ValueError("Event type must contain 1 to 120 characters.")
        payload_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        if len(payload_json.encode("utf-8")) > 65536:
            raise ValueError("Event payload exceeds the 64 KiB limit.")
        if max_pending < 1:
            raise ValueError("Pending event limit must be positive.")
        async with self.connection.execute(
            "SELECT COUNT(*) FROM event_outbox WHERE delivered_at IS NULL"
        ) as cursor:
            pending_row = await cursor.fetchone()
        if pending_row and int(pending_row[0]) >= max_pending:
            raise OverflowError("The durable event outbox is full; delivery must catch up.")
        event_id = str(uuid4())
        cursor = await self.connection.execute(
            "INSERT INTO event_outbox(id, event_type, payload_json) "
            "SELECT ?, ?, ? WHERE "
            "(SELECT COUNT(*) FROM event_outbox WHERE delivered_at IS NULL) < ?",
            (event_id, event_type, payload_json, max_pending),
        )
        if cursor.rowcount != 1:
            await self.connection.rollback()
            raise OverflowError("The durable event outbox is full; delivery must catch up.")
        await self.connection.commit()
        return event_id

    async def list_pending_events(self, limit: int = 100) -> list[dict]:
        if not 1 <= limit <= 500:
            raise ValueError("Event batch limit must be between 1 and 500.")
        async with self.connection.execute(
            "SELECT id, event_type, payload_json, created_at FROM event_outbox "
            "WHERE delivered_at IS NULL ORDER BY created_at, rowid LIMIT ?",
            (limit,),
        ) as cursor:
            rows = await cursor.fetchall()
        return [
            {
                "event_id": row["id"],
                "type": row["event_type"],
                "payload": json.loads(row["payload_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    async def mark_event_delivered(self, event_id: str) -> bool:
        cursor = await self.connection.execute(
            "UPDATE event_outbox SET delivered_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND delivered_at IS NULL",
            (event_id,),
        )
        await self.connection.commit()
        return cursor.rowcount == 1

    async def count_active_tasks(self) -> int:
        async with self.connection.execute(
            "SELECT COUNT(*) FROM tasks WHERE status IN ('QUEUED', 'RUNNING')"
        ) as cursor:
            row = await cursor.fetchone()
        return int(row[0]) if row else 0

    async def get_user_settings(self) -> dict:
        async with self.connection.execute(
            "SELECT key, value_json FROM settings ORDER BY key"
        ) as cursor:
            rows = await cursor.fetchall()
        return {row["key"]: json.loads(row["value_json"]) for row in rows}

    async def save_user_settings(self, values: dict) -> None:
        for key, value in values.items():
            await self.connection.execute(
                "INSERT INTO settings(key, value_json, updated_at) "
                "VALUES (?, ?, CURRENT_TIMESTAMP) "
                "ON CONFLICT(key) DO UPDATE SET "
                "value_json = excluded.value_json, updated_at = CURRENT_TIMESTAMP",
                (key, json.dumps(value, separators=(",", ":"), ensure_ascii=False)),
            )
        await self.connection.commit()

    async def begin_idempotent_action(self, key: str, request_hash: str, ttl_seconds: int = 86400) -> bool:
        if not key or len(key) > 128:
            raise ValueError("Idempotency key must contain 1 to 128 characters.")
        await self.connection.execute(
            "DELETE FROM idempotency_records WHERE datetime(expires_at) <= CURRENT_TIMESTAMP "
            "OR (status = 'PENDING' AND updated_at <= datetime('now', '-5 minutes'))"
        )
        cursor = await self.connection.execute(
            "INSERT OR IGNORE INTO idempotency_records(idempotency_key, request_hash, status, expires_at) "
            "VALUES (?, ?, 'PENDING', datetime('now', ?))",
            (key, request_hash, f"+{ttl_seconds} seconds"),
        )
        await self.connection.commit()
        return cursor.rowcount == 1

    async def get_idempotent_action(self, key: str, request_hash: str) -> dict | None:
        async with self.connection.execute(
            "SELECT request_hash, status, response_json FROM idempotency_records "
            "WHERE idempotency_key = ? AND datetime(expires_at) > CURRENT_TIMESTAMP",
            (key,),
        ) as cursor:
            row = await cursor.fetchone()
        if row is None:
            return None
        if row["request_hash"] != request_hash:
            raise ValueError("Idempotency key was already used with different arguments.")
        return {
            "status": row["status"],
            "response": json.loads(row["response_json"]) if row["response_json"] else None,
        }

    async def complete_idempotent_action(self, key: str, response: dict) -> None:
        await self.connection.execute(
            "UPDATE idempotency_records SET status = 'COMPLETED', response_json = ?, "
            "updated_at = CURRENT_TIMESTAMP WHERE idempotency_key = ? AND status = 'PENDING'",
            (json.dumps(response, ensure_ascii=False), key),
        )
        await self.connection.commit()

    async def abandon_idempotent_action(self, key: str) -> None:
        await self.connection.execute(
            "DELETE FROM idempotency_records WHERE idempotency_key = ? AND status = 'PENDING'",
            (key,),
        )
        await self.connection.commit()


    async def create_reminder(
        self, title: str, notes: str, due_at: str, timezone: str, recurrence: str = "none"
    ) -> dict:
        if recurrence not in {"none", "daily", "weekdays", "weekly", "monthly"}:
            raise ValueError("Unsupported reminder recurrence.")
        reminder_id = str(uuid4())
        await self.connection.execute(
            "INSERT INTO reminders(id, title, notes, due_at, timezone, recurrence) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (reminder_id, title, notes, due_at, timezone, recurrence),
        )
        await self.connection.commit()
        return await self.get_reminder(reminder_id)

    @staticmethod
    def _next_reminder_occurrence(due_at: str, timezone: str, recurrence: str, now_utc: str) -> str:
        local_due = datetime.fromisoformat(due_at).astimezone(ZoneInfo(timezone))
        now = datetime.fromisoformat(now_utc)
        candidate = local_due
        for _ in range(5000):
            if recurrence == "daily":
                candidate += timedelta(days=1)
            elif recurrence == "weekdays":
                candidate += timedelta(days=1)
                while candidate.weekday() >= 5:
                    candidate += timedelta(days=1)
            elif recurrence == "weekly":
                candidate += timedelta(weeks=1)
            elif recurrence == "monthly":
                year = candidate.year + (candidate.month // 12)
                month = candidate.month % 12 + 1
                day = min(candidate.day, calendar.monthrange(year, month)[1])
                candidate = candidate.replace(year=year, month=month, day=day)
            else:
                raise ValueError("Unsupported reminder recurrence.")
            if candidate.astimezone(UTC) > now.astimezone(UTC):
                return candidate.astimezone(UTC).isoformat()
        raise RuntimeError("Could not calculate a future reminder occurrence.")

    async def snooze_reminder(self, reminder_id: str, due_at: str) -> dict | None:
        await self.connection.execute(
            "UPDATE reminders SET due_at = ?, notified_at = NULL, updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND completed_at IS NULL",
            (due_at, reminder_id),
        )
        await self.connection.commit()
        return await self.get_reminder(reminder_id)

    async def claim_due_reminders(self, now_utc: str, limit: int = 50) -> list[dict]:
        await self.connection.execute("BEGIN IMMEDIATE")
        try:
            async with self.connection.execute(
                "SELECT * FROM reminders WHERE completed_at IS NULL AND notified_at IS NULL "
                "AND due_at <= ? ORDER BY due_at ASC LIMIT ?",
                (now_utc, limit),
            ) as cursor:
                rows = await cursor.fetchall()
            claimed = []
            for row in rows:
                item = dict(row)
                if item.get("recurrence", "none") != "none":
                    next_due = self._next_reminder_occurrence(
                        item["due_at"], item["timezone"], item["recurrence"], now_utc
                    )
                    await self.connection.execute(
                        "UPDATE reminders SET due_at = ?, notified_at = NULL, "
                        "updated_at = CURRENT_TIMESTAMP WHERE id = ? AND notified_at IS NULL",
                        (next_due, item["id"]),
                    )
                else:
                    await self.connection.execute(
                        "UPDATE reminders SET notified_at = ?, updated_at = CURRENT_TIMESTAMP "
                        "WHERE id = ? AND notified_at IS NULL",
                        (now_utc, item["id"]),
                    )
                item["notified_at"] = now_utc
                claimed.append(item)
            await self.connection.commit()
            return claimed
        except Exception:
            await self.connection.rollback()
            raise

    async def get_reminder(self, reminder_id: str) -> dict | None:
        async with self.connection.execute(
            "SELECT * FROM reminders WHERE id = ?", (reminder_id,)
        ) as cursor:
            row = await cursor.fetchone()
        return dict(row) if row else None

    async def list_reminders(self, include_completed: bool = False, limit: int = 100) -> list[dict]:
        query = "SELECT * FROM reminders"
        if not include_completed:
            query += " WHERE completed_at IS NULL"
        query += " ORDER BY due_at ASC LIMIT ?"
        async with self.connection.execute(query, (limit,)) as cursor:
            rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def update_reminder(self, reminder_id: str, values: dict) -> dict | None:
        allowed = {"title", "notes", "due_at", "timezone", "recurrence"}
        updates = {key: value for key, value in values.items() if key in allowed}
        if "due_at" in updates:
            updates["notified_at"] = None
        if values.get("completed") is not None:
            updates["completed_at"] = "CURRENT_TIMESTAMP" if values["completed"] else None
        if not updates:
            return await self.get_reminder(reminder_id)
        assignments = []
        params = []
        for key, value in updates.items():
            assignments.append(f"{key} = ?" if value != "CURRENT_TIMESTAMP" else f"{key} = CURRENT_TIMESTAMP")
            if value != "CURRENT_TIMESTAMP":
                params.append(value)
        assignments.append("updated_at = CURRENT_TIMESTAMP")
        params.append(reminder_id)
        await self.connection.execute(
            f"UPDATE reminders SET {', '.join(assignments)} WHERE id = ?", params
        )
        await self.connection.commit()
        return await self.get_reminder(reminder_id)

    async def delete_reminder(self, reminder_id: str) -> bool:
        cursor = await self.connection.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        await self.connection.commit()
        return cursor.rowcount == 1

    async def create_task(
        self, goal: str, priority: int, max_active: int | None = None
    ) -> dict:
        task_id = str(uuid4())
        if max_active is not None:
            cursor = await self.connection.execute(
                "INSERT INTO tasks(id, goal, status, priority) "
                "SELECT ?, ?, 'QUEUED', ? WHERE "
                "(SELECT COUNT(*) FROM tasks WHERE status IN ('QUEUED', 'RUNNING')) < ?",
                (task_id, goal, priority, max_active),
            )
            if cursor.rowcount != 1:
                await self.connection.rollback()
                raise TaskQueueFullError("JARVIS task queue is full.")
        else:
            await self.connection.execute(
                "INSERT INTO tasks(id, goal, status, priority) VALUES (?, ?, 'QUEUED', ?)",
                (task_id, goal, priority),
            )
        await self.connection.execute(
            "INSERT INTO tasks_fts(task_id, goal) VALUES (?, ?)", (task_id, goal)
        )
        await self.connection.commit()
        return await self.get_task(task_id)

    async def get_task(self, task_id: str) -> dict | None:
        async with self.connection.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ) as cursor:
            row = await cursor.fetchone()
        if row is None:
            return None
        item = dict(row)
        item["result"] = json.loads(item.pop("result_json")) if item["result_json"] else None
        return item

    async def list_tasks(self, limit: int = 50) -> list[dict]:
        async with self.connection.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
        ) as cursor:
            rows = await cursor.fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["result"] = json.loads(item.pop("result_json")) if item["result_json"] else None
            result.append(item)
        return result

    async def claim_task(self, task_id: str) -> bool:
        """Atomically claim only queued or retryable failed work."""
        cursor = await self.connection.execute(
            "UPDATE tasks SET status = 'RUNNING', result_json = NULL, "
            "updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND status IN ('QUEUED', 'FAILED')",
            (task_id,),
        )
        await self.connection.commit()
        return cursor.rowcount == 1

    async def update_task(self, task_id: str, status: str, result: dict | None = None) -> bool:
        """Apply a compare-and-set task transition; stale workers cannot overwrite terminal state."""
        if status == "RUNNING":
            allowed_previous = ("QUEUED", "FAILED")
        elif status in {"COMPLETED", "FAILED"}:
            allowed_previous = ("RUNNING",)
        else:
            raise ValueError("Unsupported task status transition.")

        placeholders = ", ".join("?" for _ in allowed_previous)
        result_json = json.dumps(result) if result is not None else None
        cursor = await self.connection.execute(
            "UPDATE tasks SET status = ?, result_json = ?, updated_at = CURRENT_TIMESTAMP "
            f"WHERE id = ? AND status IN ({placeholders})",
            (status, result_json, task_id, *allowed_previous),
        )
        await self.connection.commit()
        return cursor.rowcount == 1

    async def cancel_task(self, task_id: str, reason: str = "Task cancelled by user.") -> bool:
        """Atomically cancel queued/running work without overwriting a terminal result."""
        result_json = json.dumps({"code": "CANCELLED", "error": reason})
        cursor = await self.connection.execute(
            "UPDATE tasks SET status = 'CANCELLED', result_json = ?, "
            "updated_at = CURRENT_TIMESTAMP WHERE id = ? AND status IN ('QUEUED', 'RUNNING')",
            (result_json, task_id),
        )
        if cursor.rowcount == 1:
            await self.connection.execute(
                "UPDATE task_steps SET status = 'CANCELLED', "
                "result_text = COALESCE(result_text, ?) "
                "WHERE task_id = ? AND status IN ('QUEUED', 'RUNNING')",
                (reason, task_id),
            )
        await self.connection.commit()
        return cursor.rowcount == 1

    async def replace_task_steps(self, task_id: str, steps: list[dict]) -> list[dict]:
        await self.connection.execute("DELETE FROM task_steps WHERE task_id = ?", (task_id,))
        for index, step in enumerate(steps, start=1):
            await self.connection.execute(
                "INSERT INTO task_steps(id, task_id, sequence, agent_id, instruction, depends_on_json, budget_seconds, checkpoint) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    str(uuid4()), task_id, index, step["agent_id"], step["instruction"],
                    json.dumps(step.get("depends_on", [])), int(step.get("budget_seconds", 60)),
                    step.get("checkpoint", ""),
                ),
            )
        await self.connection.commit()
        return await self.list_task_steps(task_id)

    async def update_task_step(self, step_id: str, status: str, result_text: str | None = None) -> bool:
        """Apply a compare-and-set step transition so late workers cannot revive terminal steps."""
        allowed_previous = {
            "RUNNING": ("QUEUED",),
            "COMPLETED": ("RUNNING",),
            "FAILED": ("RUNNING",),
            "SKIPPED": ("QUEUED",),
            "CANCELLED": ("QUEUED", "RUNNING"),
        }
        previous = allowed_previous.get(status)
        if previous is None:
            raise ValueError("Unsupported task step status transition.")
        placeholders = ", ".join("?" for _ in previous)
        cursor = await self.connection.execute(
            "UPDATE task_steps SET status = ?, result_text = ?, updated_at = CURRENT_TIMESTAMP "
            f"WHERE id = ? AND status IN ({placeholders})",
            (status, result_text, step_id, *previous),
        )
        await self.connection.commit()
        return cursor.rowcount == 1

    async def list_task_steps(self, task_id: str) -> list[dict]:
        async with self.connection.execute(
            "SELECT * FROM task_steps WHERE task_id = ? ORDER BY sequence",
            (task_id,),
        ) as cursor:
            rows = await cursor.fetchall()
        output = []
        for row in rows:
            item = dict(row)
            if "depends_on_json" in item:
                item["depends_on"] = json.loads(item.pop("depends_on_json"))
            output.append(item)
        return output

    @staticmethod
    def _memory_vector(text: str, dimensions: int = 256) -> list[float]:
        """Deterministic local feature-hash embedding; no network or external model required."""
        weights: dict[int, float] = {}
        tokens = re.findall(r"[a-z0-9]+", text.casefold())
        features = tokens + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:], strict=False)]
        for feature in features:
            digest = hashlib.sha256(feature.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % dimensions
            sign = 1.0 if digest[4] & 1 else -1.0
            weights[index] = weights.get(index, 0.0) + sign
        vector = [weights.get(index, 0.0) for index in range(dimensions)]
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    async def _index_memory(self, memory_id: str, category: str, content: str) -> None:
        text = f"{category} {content}"
        vector = self._memory_vector(text)
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        await self.connection.execute(
            "INSERT OR REPLACE INTO memory_vectors(memory_id, encoder, dimensions, vector_json, content_hash) VALUES (?, ?, ?, ?, ?)",
            (memory_id, "jarvis-feature-hash-v1", len(vector), json.dumps(vector), digest),
        )

    async def create_memory(
        self, category: str, content: str, source: str, confidence: float,
        memory_type: str = "fact", project_id: str | None = None,
        provenance: dict | None = None, sensitivity: str = "normal",
        expires_at: str | None = None, supersedes_id: str | None = None,
    ) -> dict:
        memory_id = str(uuid4())
        if supersedes_id and not await self.get_memory(supersedes_id):
            raise ValueError("The memory being superseded does not exist.")
        await self.connection.execute(
            "INSERT INTO memories(id, category, content, source, confidence, memory_type, project_id, provenance_json, sensitivity, expires_at, supersedes_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (memory_id, category, content, source, confidence, memory_type, project_id,
             json.dumps(provenance or {}, ensure_ascii=False), sensitivity, expires_at, supersedes_id),
        )
        await self.connection.execute(
            "INSERT INTO memories_fts(memory_id, category, content) VALUES (?, ?, ?)",
            (memory_id, category, content),
        )
        await self._index_memory(memory_id, category, content)
        if supersedes_id:
            await self.connection.execute(
                "UPDATE memories SET status = 'superseded', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (supersedes_id,),
            )
            await self.connection.execute(
                "INSERT OR IGNORE INTO memory_relations(id, source_memory_id, target_memory_id, relation_type, provenance_json) VALUES (?, ?, ?, 'supersedes', ?)",
                (str(uuid4()), memory_id, supersedes_id, json.dumps(provenance or {})),
            )
        await self.connection.commit()
        return await self.get_memory(memory_id)

    async def get_memory(self, memory_id: str) -> dict | None:
        async with self.connection.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)) as cursor:
            row = await cursor.fetchone()
        if not row:
            return None
        result = dict(row)
        result["provenance"] = json.loads(result.pop("provenance_json", "{}"))
        return result

    async def list_memories(self, project_id: str | None = None, include_expired: bool = False, limit: int = 200, include_history: bool = False) -> list[dict]:
        query = "SELECT id FROM memories WHERE 1 = 1"
        params: list = []
        if not include_history:
            query += " AND status = 'active'"
        if project_id is not None:
            query += " AND project_id = ?"
            params.append(project_id)
        if not include_expired:
            query += " AND (expires_at IS NULL OR datetime(expires_at) > CURRENT_TIMESTAMP)"
        query += " ORDER BY updated_at DESC LIMIT ?"
        params.append(max(1, min(limit, 500)))
        async with self.connection.execute(query, params) as cursor:
            rows = await cursor.fetchall()
        return [item for row in rows if (item := await self.get_memory(row["id"])) is not None]

    async def search_memories(self, query: str, limit: int = 20, project_id: str | None = None) -> list[dict]:
        safe_query = '"' + query.replace('"', '""') + '"'
        sql = (
            "SELECT m.id FROM memories_fts JOIN memories m ON m.id = memories_fts.memory_id "
            "WHERE memories_fts MATCH ? AND m.status = 'active' "
            "AND m.sensitivity != 'sensitive' AND (m.expires_at IS NULL OR datetime(m.expires_at) > CURRENT_TIMESTAMP)"
        )
        params: list = [safe_query]
        if project_id is not None:
            sql += " AND (m.project_id = ? OR m.project_id IS NULL)"
            params.append(project_id)
        else:
            sql += " AND m.project_id IS NULL"
        sql += " ORDER BY memories_fts.rank LIMIT ?"
        params.append(max(1, min(limit, 100)))
        async with self.connection.execute(sql, params) as cursor:
            rows = await cursor.fetchall()
        return [item for row in rows if (item := await self.get_memory(row["id"])) is not None]

    async def search_relevant_memories(self, query: str, limit: int = 5, project_id: str | None = None) -> list[dict]:
        stop_words = {
            "about", "after", "again", "also", "and", "are", "but", "can",
            "could", "for", "from", "have", "how", "into", "just", "more",
            "please", "some", "tell", "that", "the", "their", "then", "there",
            "these", "this", "those", "through", "use", "uses", "was", "what",
            "when", "where", "which", "who", "why", "with", "would", "you",
            "your",
        }
        meaningful_terms = [
            token for token in re.findall(r"[a-zA-Z0-9_]{3,}", query.casefold())
            if token not in stop_words
        ]
        if not meaningful_terms:
            return []
        normalized_query = " ".join(meaningful_terms[:8])
        fts = await self._search_fts_terms(normalized_query, limit * 3, project_id)
        query_vector = self._memory_vector(normalized_query)
        async with self.connection.execute(
            "SELECT v.memory_id, v.vector_json FROM memory_vectors v "
            "JOIN memories m ON m.id = v.memory_id WHERE m.status = 'active' "
            "AND m.sensitivity != 'sensitive' AND (m.expires_at IS NULL OR datetime(m.expires_at) > CURRENT_TIMESTAMP)"
            + (" AND (m.project_id = ? OR m.project_id IS NULL)" if project_id is not None else " AND m.project_id IS NULL"),
            ([project_id] if project_id is not None else []),
        ) as cursor:
            vector_rows = await cursor.fetchall()
        scores: dict[str, float] = {}
        for row in vector_rows:
            vector = json.loads(row["vector_json"])
            score = sum(a * b for a, b in zip(query_vector, vector, strict=False))
            if score > 0:
                scores[row["memory_id"]] = score
        fts_rank = {item["id"]: 1.0 - index / max(1, len(fts)) for index, item in enumerate(fts)}
        ids = set(scores) | set(fts_rank)
        ranked = sorted(ids, key=lambda key: 0.65 * scores.get(key, 0.0) + 0.35 * fts_rank.get(key, 0.0), reverse=True)
        output = []
        for memory_id in ranked[:max(1, min(limit, 50))]:
            memory = await self.get_memory(memory_id)
            if memory:
                memory["retrieval"] = {"vector_score": round(scores.get(memory_id, 0.0), 4), "fts_score": round(fts_rank.get(memory_id, 0.0), 4)}
                output.append(memory)
        return output

    async def _search_fts_terms(self, query: str, limit: int, project_id: str | None) -> list[dict]:
        tokens = list(dict.fromkeys(re.findall(r"[a-zA-Z0-9_]{3,}", query.casefold())))[:8]
        if not tokens:
            return []
        expression = " OR ".join(f'"{term}"' for term in tokens)
        sql = (
            "SELECT m.id FROM memories_fts JOIN memories m ON m.id = memories_fts.memory_id "
            "WHERE memories_fts MATCH ? AND m.status = 'active' "
            "AND m.sensitivity != 'sensitive' AND (m.expires_at IS NULL OR datetime(m.expires_at) > CURRENT_TIMESTAMP)"
        )
        params: list = [expression]
        if project_id is not None:
            sql += " AND (m.project_id = ? OR m.project_id IS NULL)"
            params.append(project_id)
        else:
            sql += " AND m.project_id IS NULL"
        sql += " ORDER BY memories_fts.rank LIMIT ?"
        params.append(limit)
        async with self.connection.execute(sql, params) as cursor:
            rows = await cursor.fetchall()
        return [item for row in rows if (item := await self.get_memory(row["id"])) is not None]

    async def update_memory(
        self, memory_id: str, category: str, content: str,
        provenance: dict | None = None, confidence: float | None = None,
        sensitivity: str | None = None, expires_at: str | None = None,
    ) -> dict | None:
        memory = await self.get_memory(memory_id)
        if memory is None:
            return None
        await self.connection.execute(
            "UPDATE memories SET category = ?, content = ?, provenance_json = ?, confidence = COALESCE(?, confidence), "
            "sensitivity = COALESCE(?, sensitivity), expires_at = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (category, content, json.dumps(provenance if provenance is not None else memory["provenance"]),
             confidence, sensitivity, expires_at, memory_id),
        )
        await self.connection.execute("DELETE FROM memories_fts WHERE memory_id = ?", (memory_id,))
        await self.connection.execute(
            "INSERT INTO memories_fts(memory_id, category, content) VALUES (?, ?, ?)",
            (memory_id, category, content),
        )
        await self._index_memory(memory_id, category, content)
        await self.connection.commit()
        return await self.get_memory(memory_id)

    async def add_memory_relation(self, source_id: str, target_id: str, relation_type: str, provenance: dict | None = None) -> dict:
        if source_id == target_id:
            raise ValueError("A memory cannot relate to itself.")
        if not await self.get_memory(source_id) or not await self.get_memory(target_id):
            raise ValueError("Both related memories must exist.")
        relation_id = str(uuid4())
        await self.connection.execute(
            "INSERT OR IGNORE INTO memory_relations(id, source_memory_id, target_memory_id, relation_type, provenance_json) VALUES (?, ?, ?, ?, ?)",
            (relation_id, source_id, target_id, relation_type, json.dumps(provenance or {})),
        )
        await self.connection.commit()
        return {"id": relation_id, "source_memory_id": source_id, "target_memory_id": target_id, "relation_type": relation_type}

    async def get_memory_relations(self, memory_id: str) -> list[dict]:
        async with self.connection.execute(
            "SELECT * FROM memory_relations WHERE source_memory_id = ? OR target_memory_id = ?",
            (memory_id, memory_id),
        ) as cursor:
            return [dict(row) for row in await cursor.fetchall()]

    async def detect_memory_conflicts(self, category: str, content: str, project_id: str | None = None) -> list[dict]:
        candidates = await self.search_relevant_memories(content, 10, project_id)
        terms = set(re.findall(r"[a-z0-9]{3,}", content.casefold()))
        conflicts = []
        for item in candidates:
            if item["category"] != category:
                continue
            if item["content"].casefold() == content.casefold():
                conflicts.append({**item, "reason": "exact duplicate; keep the existing record or explicitly supersede it"})
                continue
            other = set(re.findall(r"[a-z0-9]{3,}", item["content"].casefold()))
            overlap = len(terms & other) / max(1, len(terms | other))
            if overlap >= 0.35:
                conflicts.append({**item, "reason": "similar fact in same category; user confirmation required"})
        return conflicts

    async def delete_memory(self, memory_id: str) -> bool:
        memory = await self.get_memory(memory_id)
        if memory is None:
            return False
        await self.connection.execute("DELETE FROM memories_fts WHERE memory_id = ?", (memory_id,))
        await self.connection.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        await self.connection.commit()
        return True

    async def expire_memories(self) -> int:
        async with self.connection.execute(
            "SELECT id FROM memories WHERE expires_at IS NOT NULL AND datetime(expires_at) <= CURRENT_TIMESTAMP"
        ) as cursor:
            rows = await cursor.fetchall()
        for row in rows:
            await self.delete_memory(row["id"])
        return len(rows)

    async def rebuild_memory_indexes(self) -> dict:
        await self.connection.execute("DELETE FROM memories_fts")
        await self.connection.execute("DELETE FROM memory_vectors")
        async with self.connection.execute("SELECT id, category, content FROM memories WHERE status = 'active'") as cursor:
            rows = await cursor.fetchall()
        for row in rows:
            await self.connection.execute(
                "INSERT INTO memories_fts(memory_id, category, content) VALUES (?, ?, ?)",
                (row["id"], row["category"], row["content"]),
            )
            await self._index_memory(row["id"], row["category"], row["content"])
        await self.connection.commit()
        return {"indexed": len(rows), "encoder": "jarvis-feature-hash-v1"}

    async def export_memories(self, project_id: str | None = None) -> dict:
        memories = await self.list_memories(
            project_id=project_id, include_expired=True, limit=500, include_history=True
        )
        relation_map = {}
        for item in memories:
            for relation in await self.get_memory_relations(item["id"]):
                relation_map[relation["id"]] = relation
        return {"schema_version": 1, "memories": memories, "relations": list(relation_map.values())}

    async def delete_memories_by_source(self, source_type: str, source_id: str) -> int:
        async with self.connection.execute(
            "SELECT id FROM memories WHERE json_extract(provenance_json, '$.source_type') = ? "
            "AND json_extract(provenance_json, '$.source_id') = ?",
            (source_type, source_id),
        ) as cursor:
            rows = await cursor.fetchall()
        for row in rows:
            await self.delete_memory(row["id"])
        return len(rows)

    async def delete_all_memories(self, project_id: str | None = None) -> int:
        sql = "SELECT id FROM memories" + (" WHERE project_id = ?" if project_id is not None else "")
        async with self.connection.execute(sql, ([project_id] if project_id is not None else [])) as cursor:
            rows = await cursor.fetchall()
        for row in rows:
            await self.delete_memory(row["id"])
        return len(rows)



    async def create_research_session(
        self, query: str, provider: str, sources: list[dict]
    ) -> dict:
        if not query.strip() or len(query) > 500 or len(sources) > 10:
            raise ValueError("Research session query or source count is outside its limit.")
        session_id = str(uuid4())
        await self.connection.execute(
            "INSERT INTO research_sessions(id, query, provider) VALUES (?, ?, ?)",
            (session_id, query.strip(), provider[:40]),
        )
        for source in sources:
            await self.connection.execute(
                "INSERT INTO research_sources(id, session_id, rank, title, url, description, age) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    str(uuid4()), session_id, int(source.get("rank", 0)),
                    str(source.get("title", ""))[:500], str(source.get("url", ""))[:2048],
                    str(source.get("description", ""))[:2000], str(source.get("age", ""))[:80],
                ),
            )
        await self.connection.commit()
        return await self.get_research_session(session_id)

    async def get_research_session(self, session_id: str) -> dict | None:
        async with self.connection.execute(
            "SELECT * FROM research_sessions WHERE id = ?", (session_id,)
        ) as cursor:
            row = await cursor.fetchone()
        if row is None:
            return None
        async with self.connection.execute(
            "SELECT * FROM research_sources WHERE session_id = ? ORDER BY rank, created_at",
            (session_id,),
        ) as cursor:
            sources = [dict(item) for item in await cursor.fetchall()]
        return {**dict(row), "sources": sources}

    async def get_research_source(self, session_id: str, source_id: str) -> dict | None:
        async with self.connection.execute(
            "SELECT * FROM research_sources WHERE session_id = ? AND id = ?",
            (session_id, source_id),
        ) as cursor:
            row = await cursor.fetchone()
        return dict(row) if row else None

    async def save_research_source_page(
        self, session_id: str, source_id: str, page: dict
    ) -> dict | None:
        cursor = await self.connection.execute(
            "UPDATE research_sources SET page_content = ?, resolved_url = ?, page_status = ?, "
            "redirect_count = ?, truncated = ?, fetched_at = CURRENT_TIMESTAMP "
            "WHERE session_id = ? AND id = ?",
            (
                str(page.get("content", ""))[:30000], str(page.get("source_url", ""))[:2048],
                int(page.get("status_code", 0)), int(page.get("redirect_count", 0)),
                int(bool(page.get("truncated", False))), session_id, source_id,
            ),
        )
        await self.connection.commit()
        if cursor.rowcount != 1:
            return None
        return await self.get_research_source(session_id, source_id)

    async def save_research_report(self, session_id: str, report_text: str) -> bool:
        cursor = await self.connection.execute(
            "UPDATE research_sessions SET report_text = ?, status = 'REPORT_READY', "
            "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (report_text[:30000], session_id),
        )
        await self.connection.commit()
        return cursor.rowcount == 1

    async def list_research_sessions(self, limit: int = 50) -> list[dict]:
        if not 1 <= limit <= 100:
            raise ValueError("Research session limit must be between 1 and 100.")
        async with self.connection.execute(
            "SELECT s.id, s.query, s.provider, s.status, s.created_at, s.updated_at, "
            "COUNT(r.id) AS source_count "
            "FROM research_sessions s LEFT JOIN research_sources r ON r.session_id = s.id "
            "GROUP BY s.id ORDER BY s.updated_at DESC, s.rowid DESC LIMIT ?",
            (limit,),
        ) as cursor:
            return [dict(row) for row in await cursor.fetchall()]

    async def delete_research_session(self, session_id: str) -> bool:
        cursor = await self.connection.execute(
            "DELETE FROM research_sessions WHERE id = ?", (session_id,)
        )
        await self.connection.commit()
        return cursor.rowcount == 1

    async def get_conversation_summary(self, conversation_id: str) -> dict:
        async with self.connection.execute(
            "SELECT summary, summary_message_count FROM conversations WHERE id = ?", (conversation_id,)
        ) as cursor:
            row = await cursor.fetchone()
        return {"summary": row["summary"], "message_count": row["summary_message_count"]} if row else {"summary": None, "message_count": 0}

    async def save_conversation_summary(self, conversation_id: str, summary: str, message_count: int) -> None:
        await self.connection.execute(
            "UPDATE conversations SET summary = ?, summary_message_count = ?, summary_updated_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (summary[:12000], max(0, message_count), conversation_id),
        )
        await self.connection.commit()

    async def create_conversation(self, title: str = "New conversation") -> str:
        conversation_id = str(uuid4())
        await self.connection.execute(
            "INSERT INTO conversations(id, title) VALUES (?, ?)", (conversation_id, title)
        )
        await self.connection.commit()
        return conversation_id

    async def add_message(self, conversation_id: str, role: str, content: str) -> None:
        message_id = str(uuid4())
        await self.connection.execute(
            "INSERT INTO messages(id, conversation_id, role, content) VALUES (?, ?, ?, ?)",
            (message_id, conversation_id, role, content),
        )
        await self.connection.execute(
            "INSERT INTO messages_fts(message_id, conversation_id, content) VALUES (?, ?, ?)",
            (message_id, conversation_id, content),
        )
        await self.connection.execute(
            "UPDATE conversations SET "
            "title = CASE WHEN title = 'New conversation' AND ? = 'user' "
            "THEN substr(?, 1, 60) ELSE title END, "
            "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (role, content, conversation_id),
        )
        await self.connection.commit()

    async def conversation_exists(self, conversation_id: str) -> bool:
        async with self.connection.execute(
            "SELECT 1 FROM conversations WHERE id = ?", (conversation_id,)
        ) as cursor:
            return await cursor.fetchone() is not None

    async def get_messages(self, conversation_id: str) -> list[dict]:
        async with self.connection.execute(
            "SELECT role, content, created_at FROM messages "
            "WHERE conversation_id = ? ORDER BY created_at, rowid",
            (conversation_id,),
        ) as cursor:
            rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def delete_conversation(self, conversation_id: str) -> bool:
        exists = await self.conversation_exists(conversation_id)
        if not exists:
            return False
        await self.connection.execute(
            "DELETE FROM memories_fts WHERE memory_id IN ("
            "SELECT id FROM memories WHERE json_extract(provenance_json, '$.source_type') = 'conversation' "
            "AND json_extract(provenance_json, '$.source_id') = ?)",
            (conversation_id,),
        )
        await self.connection.execute(
            "DELETE FROM memories WHERE json_extract(provenance_json, '$.source_type') = 'conversation' "
            "AND json_extract(provenance_json, '$.source_id') = ?",
            (conversation_id,),
        )
        await self.connection.execute(
            "DELETE FROM messages_fts WHERE conversation_id = ?",
            (conversation_id,),
        )
        await self.connection.execute(
            "DELETE FROM conversations WHERE id = ?",
            (conversation_id,),
        )
        await self.connection.commit()
        return True

    async def list_conversations(self, limit: int = 50) -> list[dict]:
        async with self.connection.execute(
            "SELECT * FROM conversations ORDER BY updated_at DESC LIMIT ?", (limit,)
        ) as cursor:
            rows = await cursor.fetchall()
        return [dict(row) for row in rows]
