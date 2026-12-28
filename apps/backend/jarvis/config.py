from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JARVIS_", env_file=".env", extra="ignore")

    env: str = "development"
    log_level: str = "INFO"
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

    @property
    def workspace_dir(self) -> Path:
        return self.data_dir.parent / "workspace"

    @property
    def database_path(self) -> Path:
        return self.data_dir / "database" / "jarvis.sqlite3"


@lru_cache
def get_settings() -> Settings:
    return Settings()
