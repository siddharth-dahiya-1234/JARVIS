import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from .database import Database


class ApprovalError(PermissionError):
    pass


class ApprovalService:
    """Single-use, argument-bound approvals for sensitive tool execution."""

    def __init__(self, database: Database, ttl_seconds: int = 300) -> None:
        self.database = database
        self.ttl_seconds = ttl_seconds

    @staticmethod
    def _canonical_arguments(arguments: dict) -> str:
        return json.dumps(arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    @classmethod
    def _arguments_hash(cls, arguments: dict) -> str:
        return hashlib.sha256(cls._canonical_arguments(arguments).encode("utf-8")).hexdigest()

    async def _audit(self, action: str, tool_id: str, decision: str, approval_id: str) -> None:
        await self.database.record_audit_event(
            actor="local_user",
            action=action,
            resource=tool_id,
            decision=decision,
            correlation_id=approval_id,
        )

    async def create_request(self, tool_id: str, arguments: dict) -> dict:
        approval_id = str(uuid4())
        now = datetime.now(UTC)
        expires_at = (now + timedelta(seconds=self.ttl_seconds)).isoformat()
        arguments_json = self._canonical_arguments(arguments)
        await self.database.connection.execute(
            "INSERT INTO approvals(id, tool_id, arguments_json, arguments_hash, status, expires_at) "
            "VALUES (?, ?, ?, ?, 'PENDING', ?)",
            (approval_id, tool_id, arguments_json, self._arguments_hash(arguments), expires_at),
        )
        await self.database.connection.commit()
        await self._audit("approval.create", tool_id, "PENDING", approval_id)
        return await self.get_request(approval_id)

    async def get_request(self, approval_id: str) -> dict | None:
        async with self.database.connection.execute(
            "SELECT id, tool_id, arguments_json, status, expires_at, created_at, updated_at "
            "FROM approvals WHERE id = ?",
            (approval_id,),
        ) as cursor:
            row = await cursor.fetchone()
        if row is None:
            return None
        item = dict(row)
        item["arguments"] = json.loads(item.pop("arguments_json"))
        return item

    async def list_requests(self, limit: int = 50) -> list[dict]:
        now = datetime.now(UTC).isoformat()
        async with self.database.connection.execute(
            "SELECT id, tool_id FROM approvals "
            "WHERE status IN ('PENDING', 'APPROVED') AND expires_at <= ?",
            (now,),
        ) as cursor:
            expired = await cursor.fetchall()
        await self.database.connection.execute(
            "UPDATE approvals SET status = 'EXPIRED', updated_at = CURRENT_TIMESTAMP "
            "WHERE status IN ('PENDING', 'APPROVED') AND expires_at <= ?",
            (now,),
        )
        await self.database.connection.commit()
        for item in expired:
            await self._audit("approval.expire", item["tool_id"], "EXPIRED", item["id"])
        async with self.database.connection.execute(
            "SELECT id FROM approvals ORDER BY created_at DESC LIMIT ?", (limit,)
        ) as cursor:
            rows = await cursor.fetchall()
        result = []
        for row in rows:
            item = await self.get_request(row["id"])
            if item is not None:
                result.append(item)
        return result

    async def approve(self, approval_id: str) -> dict:
        now = datetime.now(UTC).isoformat()
        cursor = await self.database.connection.execute(
            "UPDATE approvals SET status = 'APPROVED', updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND status = 'PENDING' AND expires_at > ?",
            (approval_id, now),
        )
        await self.database.connection.commit()
        if cursor.rowcount != 1:
            item = await self.get_request(approval_id)
            if item is None:
                raise KeyError("Approval request not found.")
            raise ApprovalError("Approval is expired or is no longer pending.")
        item = await self.get_request(approval_id)
        await self._audit("approval.approve", item["tool_id"], "APPROVED", approval_id)
        return item

    async def reject(self, approval_id: str) -> dict:
        now = datetime.now(UTC).isoformat()
        cursor = await self.database.connection.execute(
            "UPDATE approvals SET status = 'REJECTED', updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND status = 'PENDING' AND expires_at > ?",
            (approval_id, now),
        )
        await self.database.connection.commit()
        if cursor.rowcount != 1:
            item = await self.get_request(approval_id)
            if item is None:
                raise KeyError("Approval request not found.")
            raise ApprovalError("Approval is expired or is no longer pending.")
        item = await self.get_request(approval_id)
        await self._audit("approval.reject", item["tool_id"], "REJECTED", approval_id)
        return item

    async def consume(self, approval_id: str, tool_id: str, arguments: dict) -> None:
        item = await self.get_request(approval_id)
        if item is None:
            raise ApprovalError("A valid approval is required.")
        if item["tool_id"] != tool_id:
            await self._audit("approval.consume", tool_id, "DENIED_TOOL_MISMATCH", approval_id)
            raise ApprovalError("Approval does not authorize this tool.")
        stored_hash = await self._stored_hash(approval_id)
        supplied_hash = self._arguments_hash(arguments)
        if not hmac.compare_digest(stored_hash or "", supplied_hash):
            await self._audit("approval.consume", tool_id, "DENIED_ARGUMENT_MISMATCH", approval_id)
            raise ApprovalError("Approval does not match these tool arguments.")
        now = datetime.now(UTC).isoformat()
        cursor = await self.database.connection.execute(
            "UPDATE approvals SET status = 'CONSUMED', updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND status = 'APPROVED' AND expires_at > ?",
            (approval_id, now),
        )
        await self.database.connection.commit()
        if cursor.rowcount != 1:
            await self._audit("approval.consume", tool_id, "DENIED_REPLAY_OR_EXPIRED", approval_id)
            raise ApprovalError("Approval is expired, pending, or has already been used.")
        await self._audit("approval.consume", tool_id, "CONSUMED", approval_id)

    async def _stored_hash(self, approval_id: str) -> str | None:
        async with self.database.connection.execute(
            "SELECT arguments_hash FROM approvals WHERE id = ?", (approval_id,)
        ) as cursor:
            row = await cursor.fetchone()
        return row["arguments_hash"] if row else None
