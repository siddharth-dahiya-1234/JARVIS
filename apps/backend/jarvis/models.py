from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


class ServiceState(StrEnum):
    NOT_CONFIGURED = "NOT_CONFIGURED"
    STARTING = "STARTING"
    READY = "READY"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"
    FAILED = "FAILED"
    STOPPED = "STOPPED"


class ServiceHealth(BaseModel):
    service_id: str
    state: ServiceState
    message: str
    reason_code: str = Field(default="STATUS_REPORTED", min_length=1, max_length=80)
    checked_at: datetime = Field(default_factory=utc_now)


class HealthResponse(BaseModel):
    status: str
    version: str
    services: list[ServiceHealth]


class ErrorDetail(BaseModel):
    code: str
    message: str
    retryable: bool = False
    request_id: str = Field(default_factory=lambda: str(uuid4()))


class ErrorResponse(BaseModel):
    error: ErrorDetail


class TaskCreate(BaseModel):
    goal: str = Field(min_length=1, max_length=4000)
    priority: int = Field(default=5, ge=1, le=10)


class TaskRecord(BaseModel):
    task_id: str
    goal: str
    status: str
    priority: int
    created_at: datetime
    result: dict[str, Any] | None = None


class ChatMessage(BaseModel):
    role: str = Field(pattern="^(system|user|assistant)$")
    content: str = Field(min_length=1, max_length=30000)


class ChatRequest(BaseModel):
    conversation_id: str | None = None
    provider: str = Field(default="openai", pattern="^(openai|anthropic|google|ollama)$")
    model: str | None = Field(default=None, max_length=120)
    include_memories: bool = False
    messages: list[ChatMessage] = Field(min_length=1, max_length=80)


class ChatResponse(BaseModel):
    conversation_id: str
    provider: str
    model: str
    text: str
    usage: dict


class MemoryCreate(BaseModel):
    category: str = Field(default="general", min_length=1, max_length=80)
    content: str = Field(min_length=1, max_length=10000)
    source: str = Field(default="user", min_length=1, max_length=120)
    confidence: float = Field(default=1.0, ge=0, le=1)


class MemorySearch(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=20, ge=1, le=100)


class MemoryUpdate(BaseModel):
    category: str = Field(min_length=1, max_length=80)
    content: str = Field(min_length=1, max_length=10000)


class TaskRun(BaseModel):
    provider: str = Field(default="openai", pattern="^(openai|anthropic|google|ollama)$")
    model: str | None = Field(default=None, max_length=120)


class ApprovalCreate(BaseModel):
    tool_id: str = Field(min_length=1, max_length=120)
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolExecute(BaseModel):
    arguments: dict[str, Any] = Field(default_factory=dict)
    approval_id: str | None = Field(default=None, max_length=80)


class FileSearch(BaseModel):
    query: str = Field(min_length=1, max_length=300)
    limit: int = Field(default=50, ge=1, le=200)


class FileContentSearch(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=50, ge=1, le=100)



class BrowserURLRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)



class BrowserResearchRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)
