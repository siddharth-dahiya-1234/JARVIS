from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator


def utc_now() -> datetime:
    return datetime.now(UTC)


def _validate_iana_timezone(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("timezone must be a valid IANA time zone.") from exc
    return value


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


class UserSettings(BaseModel):
    model_config = {"extra": "forbid"}

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    voice_mode: Literal["push_to_talk", "wake_word", "disabled"] = "push_to_talk"
    max_active_tasks: int = Field(default=100, ge=1, le=1000)
    max_pending_events: int = Field(default=5000, ge=100, le=100000)
    max_workspace_scan_bytes: int = Field(default=100_000_000, ge=1_000_000, le=2_000_000_000)


class UserSettingsUpdate(BaseModel):
    model_config = {"extra": "forbid"}

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] | None = None
    voice_mode: Literal["push_to_talk", "wake_word", "disabled"] | None = None
    max_active_tasks: int | None = Field(default=None, ge=1, le=1000)
    max_pending_events: int | None = Field(default=None, ge=100, le=100000)
    max_workspace_scan_bytes: int | None = Field(default=None, ge=1_000_000, le=2_000_000_000)


class SettingsImport(BaseModel):
    model_config = {"extra": "forbid"}

    schema_version: Literal[1]
    config: UserSettings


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
    idempotency_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9._:-]{8,128}$")
    messages: list[ChatMessage] = Field(min_length=1, max_length=80)


class ChatResponse(BaseModel):
    conversation_id: str
    provider: str
    model: str
    text: str
    usage: dict
    intent: dict = Field(default_factory=dict)
    provenance: list[dict] = Field(default_factory=list)
    context_tokens_estimate: int = 0
    latency_ms: float = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    estimated_cost_usd: float | None = None
    cost_estimate_status: str = "pricing_not_configured"
    fallback_used: bool = False
    verified: bool = False


class MemoryCreate(BaseModel):
    model_config = {"extra": "forbid"}
    category: str = Field(default="general", min_length=1, max_length=80)
    content: str = Field(min_length=1, max_length=10000)
    source: str = Field(default="user", min_length=1, max_length=120)
    confidence: float = Field(default=1.0, ge=0, le=1)
    memory_type: str = Field(default="fact", pattern="^(fact|preference|goal|decision|relationship|project|event|procedure)$")
    project_id: str | None = Field(default=None, max_length=120)
    provenance: dict[str, Any] = Field(default_factory=dict)
    sensitivity: str = Field(default="normal", pattern="^(normal|private|sensitive)$")
    expires_at: str | None = Field(default=None, max_length=40)
    supersedes_id: str | None = Field(default=None, max_length=80)

class MemorySearch(BaseModel):
    model_config = {"extra": "forbid"}
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=20, ge=1, le=100)
    project_id: str | None = Field(default=None, max_length=120)

class MemoryUpdate(BaseModel):
    model_config = {"extra": "forbid"}
    category: str = Field(min_length=1, max_length=80)
    content: str = Field(min_length=1, max_length=10000)
    provenance: dict[str, Any] | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    sensitivity: str | None = Field(default=None, pattern="^(normal|private|sensitive)$")
    expires_at: str | None = Field(default=None, max_length=40)

class MemoryRelationCreate(BaseModel):
    model_config = {"extra": "forbid"}
    target_memory_id: str = Field(min_length=1, max_length=80)
    relation_type: str = Field(min_length=1, max_length=40)
    provenance: dict[str, Any] = Field(default_factory=dict)

class MemoryIngest(BaseModel):
    model_config = {"extra": "forbid"}
    source_type: str = Field(pattern="^(conversation|file|integration)$")
    source_id: str = Field(min_length=1, max_length=300)
    content: str = Field(min_length=1, max_length=20000)
    approved: bool = False
    category: str = Field(default="ingested", min_length=1, max_length=80)
    project_id: str | None = Field(default=None, max_length=120)
    sensitivity: str = Field(default="normal", pattern="^(normal|private|sensitive)$")
    provenance: dict[str, Any] = Field(default_factory=dict)


class TaskRun(BaseModel):
    provider: str = Field(default="openai", pattern="^(openai|anthropic|google|ollama)$")
    model: str | None = Field(default=None, max_length=120)


class ApprovalCreate(BaseModel):
    tool_id: str = Field(min_length=1, max_length=120)
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolExecute(BaseModel):
    arguments: dict[str, Any] = Field(default_factory=dict)
    approval_id: str | None = Field(default=None, max_length=80)
    idempotency_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9._:-]{8,128}$")


class FileSearch(BaseModel):
    query: str = Field(min_length=1, max_length=300)
    limit: int = Field(default=50, ge=1, le=200)


class FileContentSearch(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=50, ge=1, le=100)



class ResearchSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=8, ge=1, le=10)


class BrowserURLRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)



class BrowserResearchRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


class BrainRouteRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class AgentUpdate(BaseModel):
    model_config = {"extra": "forbid"}

    enabled: bool


class CSVAnalysisRequest(BaseModel):
    path: str = Field(min_length=1, max_length=1024)
    max_rows: int = Field(default=5000, ge=1, le=10000)


class ResearchSessionCreate(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=8, ge=1, le=10)


class ResearchReportRequest(BaseModel):
    provider: Literal["openai", "anthropic", "google", "ollama"] = "openai"
    model: str | None = Field(default=None, max_length=120)


class DocumentReadRequest(BaseModel):
    path: str = Field(min_length=1, max_length=1024)
    max_characters: int = Field(default=50000, ge=1000, le=100000)


class DocumentReadResponse(BaseModel):
    path: str
    format: str
    page_count: int | None = None
    text: str
    character_count: int
    truncated: bool
    read_only: Literal[True] = True


class ReminderCreate(BaseModel):
    model_config = {"extra": "forbid"}
    title: str = Field(min_length=1, max_length=160)
    due_at: datetime
    notes: str = Field(default="", max_length=2000)
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=80)
    recurrence: Literal["none", "daily", "weekdays", "weekly", "monthly"] = "none"

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        return _validate_iana_timezone(value)


class ReminderUpdate(BaseModel):
    model_config = {"extra": "forbid"}
    title: str | None = Field(default=None, min_length=1, max_length=160)
    due_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)
    timezone: str | None = Field(default=None, min_length=1, max_length=80)
    recurrence: Literal["none", "daily", "weekdays", "weekly", "monthly"] | None = None
    completed: bool | None = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        return _validate_iana_timezone(value)


class ReminderSnooze(BaseModel):
    model_config = {"extra": "forbid"}
    minutes: int = Field(default=15, ge=1, le=10080)
