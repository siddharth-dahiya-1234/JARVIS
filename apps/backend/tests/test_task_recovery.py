from pathlib import Path

import pytest

from jarvis.database import Database


@pytest.mark.asyncio
async def test_recovery_marks_interrupted_tasks_and_steps(tmp_path: Path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        task = await database.create_task("Resume my interrupted research", 5)
        await database.update_task(task["id"], "RUNNING")
        steps = await database.replace_task_steps(
            task["id"],
            [
                {"agent_id": "research", "instruction": "Collect sources"},
                {"agent_id": "qa", "instruction": "Verify findings"},
            ],
        )
        await database.update_task_step(steps[0]["id"], "RUNNING")
        await database.update_task_step(steps[1]["id"], "QUEUED")

        recovered = await database.recover_interrupted_tasks()
        assert recovered == 1

        updated = await database.get_task(task["id"])
        assert updated["status"] == "FAILED"
        assert updated["result"]["code"] == "INTERRUPTED_BY_RESTART"
        assert "run it again" in updated["result"]["error"]

        updated_steps = await database.list_task_steps(task["id"])
        assert updated_steps[0]["status"] == "FAILED"
        assert updated_steps[1]["status"] == "SKIPPED"
        assert await database.recover_interrupted_tasks() == 0
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_recovery_does_not_change_queued_or_completed_tasks(tmp_path: Path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        queued = await database.create_task("Still waiting", 5)
        completed = await database.create_task("Already finished", 5)
        assert await database.claim_task(completed["id"]) is True
        assert await database.update_task(completed["id"], "COMPLETED", {"text": "Done"}) is True

        assert await database.recover_interrupted_tasks() == 0
        assert (await database.get_task(queued["id"]))["status"] == "QUEUED"
        finished = await database.get_task(completed["id"])
        assert finished["status"] == "COMPLETED"
        assert finished["result"] == {"text": "Done"}
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_task_claim_is_atomic_and_allows_failed_task_retry(tmp_path: Path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        task = await database.create_task("Run once at a time", 5)
        assert await database.claim_task(task["id"]) is True
        assert await database.claim_task(task["id"]) is False

        await database.update_task(task["id"], "FAILED", {"error": "temporary failure"})
        assert await database.claim_task(task["id"]) is True
        assert await database.claim_task(task["id"]) is False

        await database.update_task(task["id"], "COMPLETED", {"text": "finished"})
        assert await database.claim_task(task["id"]) is False
        assert await database.update_task(task["id"], "FAILED", {"error": "late worker"}) is False
        assert (await database.get_task(task["id"]))["result"] == {"text": "finished"}
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_task_state_transitions_reject_stale_or_invalid_updates(tmp_path: Path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        task = await database.create_task("Protect task state", 5)
        assert await database.update_task(task["id"], "COMPLETED", {"text": "forged"}) is False
        assert (await database.get_task(task["id"]))["status"] == "QUEUED"

        assert await database.claim_task(task["id"]) is True
        assert await database.update_task(task["id"], "RUNNING") is False
        assert await database.update_task(task["id"], "COMPLETED", {"text": "valid"}) is True
        assert await database.update_task(task["id"], "COMPLETED", {"text": "duplicate"}) is False
        with pytest.raises(ValueError):
            await database.update_task(task["id"], "CANCELLED")
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_task_cancellation_is_atomic_and_terminal(tmp_path: Path):
    database = Database(tmp_path / "jarvis.sqlite3")
    await database.connect()
    try:
        queued = await database.create_task("Cancel before execution", 5)
        assert await database.cancel_task(queued["id"]) is True
        cancelled = await database.get_task(queued["id"])
        assert cancelled["status"] == "CANCELLED"
        assert cancelled["result"] == {
            "code": "CANCELLED",
            "error": "Task cancelled by user.",
        }
        assert await database.cancel_task(queued["id"]) is False
        assert await database.claim_task(queued["id"]) is False

        running = await database.create_task("Cancel running work", 5)
        assert await database.claim_task(running["id"]) is True
        steps = await database.replace_task_steps(
            running["id"],
            [
                {"agent_id": "research", "instruction": "Collect sources"},
                {"agent_id": "qa", "instruction": "Verify results"},
            ],
        )
        await database.update_task_step(steps[0]["id"], "RUNNING")
        assert await database.cancel_task(running["id"], "Stopped by test.") is True
        assert await database.update_task(running["id"], "COMPLETED", {"text": "late"}) is False
        final = await database.get_task(running["id"])
        assert final["status"] == "CANCELLED"
        assert final["result"]["error"] == "Stopped by test."
        final_steps = await database.list_task_steps(running["id"])
        assert all(step["status"] == "CANCELLED" for step in final_steps)
        assert await database.update_task_step(
            steps[0]["id"], "COMPLETED", "Late worker result."
        ) is False
        assert (await database.list_task_steps(running["id"]))[0]["status"] == "CANCELLED"

        completed = await database.create_task("Do not cancel completed work", 5)
        assert await database.claim_task(completed["id"]) is True
        assert await database.update_task(completed["id"], "COMPLETED", {"text": "Done"}) is True
        assert await database.cancel_task(completed["id"]) is False
    finally:
        await database.close()
