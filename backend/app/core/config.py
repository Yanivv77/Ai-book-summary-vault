from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://books:books@localhost:5432/books"
    storage_dir: Path = Path("storage")
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["http://localhost:5173"])
    max_upload_mb: int = 100

    # bge-base picks noticeably more substantive sentences than bge-small (~3x slower, still CPU-only).
    embedding_model: str = "BAAI/bge-base-en-v1.5"
    embedding_cache_dir: Path = Path(".cache/fastembed")
    index_passages: bool = True

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-5"

    # Set APP_PASSWORD on any server reachable from the internet; empty = open (local use).
    app_password: str | None = None
    # Signs session cookies. Optional: derived from APP_PASSWORD when empty.
    secret_key: str | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("storage_dir", "embedding_cache_dir")
    @classmethod
    def _resolve(cls, value: Path) -> Path:
        return value if value.is_absolute() else BACKEND_DIR / value

    @property
    def ai_enabled(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def auth_required(self) -> bool:
        return bool(self.app_password)


@lru_cache
def get_settings() -> Settings:
    return Settings()
