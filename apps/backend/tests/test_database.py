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
