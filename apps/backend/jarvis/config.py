import json
import math
from functools import lru_cache
from pathlib import Path
from ipaddress import ip_address
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JARVIS_", env_file=".env", extra="ignore", validate_default=True)

    env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    host: str = "127.0.0.1"
    port: int = Field(default=8765, ge=1024, le=65535)
    data_dir: Path = Path("./data")
    enable_telemetry: bool = False
    voice_mode: str = "push_to_talk"
    voice_model: str = "base"
    voice_model_dir: Path | None = None
    max_voice_upload_mb: int = Field(default=20, ge=1, le=100)
    local_token: str | None = None
    task_concurrency: int = Field(default=8, ge=1, le=64)
    provider_concurrency: int = Field(default=4, ge=1, le=32)
    network_concurrency: int = Field(default=4, ge=1, le=32)
    cpu_worker_concurrency: int = Field(default=2, ge=1, le=16)
    max_active_tasks: int = Field(default=100, ge=1, le=1000)
    max_pending_events: int = Field(default=5000, ge=100, le=100000)
    max_workspace_scan_bytes: int = Field(default=100_000_000, ge=1_000_000, le=2_000_000_000)
    max_process_memory_mb: int = Field(default=4096, ge=512, le=65536)
    min_free_disk_mb: int = Field(default=2048, ge=256, le=1048576)
    min_free_gpu_mb: int = Field(default=512, ge=0, le=65536)
    max_cpu_percent: float = Field(default=95.0, ge=50.0, le=100.0)
    model_pricing_json: str = "{}"
    brave_search_api_key: SecretStr | None = None
    max_provider_requests_per_minute: int = Field(default=60, ge=1, le=600)
    max_network_requests_per_minute: int = Field(default=120, ge=1, le=1200)

    @field_validator("model_pricing_json")
    @classmethod
    def validate_model_pricing(cls, value: str) -> str:
        if len(value) > 20000:
            raise ValueError("Model pricing configuration is too large.")
        try:
            payload = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError("Model pricing configuration must be valid JSON.") from exc
        if not isinstance(payload, dict) or len(payload) > 100:
            raise ValueError("Model pricing configuration must be an object with at most 100 entries.")
        for model, rates in payload.items():
            if not isinstance(model, str) or not model or not isinstance(rates, dict):
                raise ValueError("Each pricing entry must map a model name to an object.")
            for key in ("input_per_million_usd", "output_per_million_usd"):
                rate = rates.get(key)
                if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not math.isfinite(rate) or rate < 0 or rate > 100000:
                    raise ValueError("Model token prices must be finite non-negative USD rates per million tokens.")
        return value

    @field_validator("host")
    @classmethod
    def require_loopback_host(cls, value: str) -> str:
        if value.lower() == "localhost":
            return "127.0.0.1"
        try:
            address = ip_address(value)
        except ValueError as exc:
            raise ValueError("The local API host must be a loopback IP address.") from exc
        if not address.is_loopback:
            raise ValueError("The local API host must be loopback-only.")
        return str(address)

    @field_validator("local_token")
    @classmethod
    def require_strong_local_token(cls, value: str | None) -> str | None:
        if value is not None and len(value) < 32:
            raise ValueError("JARVIS_LOCAL_TOKEN must contain at least 32 characters.")
        return value

    @field_validator("voice_mode")
    @classmethod
    def validate_voice_mode(cls, value: str) -> str:
        if value not in {"push_to_talk", "wake_word", "disabled"}:
            raise ValueError("Voice mode must be push_to_talk, wake_word, or disabled.")
        return value

    @property
    def workspace_dir(self) -> Path:
        return self.data_dir.parent / "workspace"

    @property
    def database_path(self) -> Path:
        return self.data_dir / "database" / "jarvis.sqlite3"


@lru_cache
def get_settings() -> Settings:
    return Settings()
