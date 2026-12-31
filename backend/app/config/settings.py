"""Environment-driven runtime settings for the local ledger backend."""

from __future__ import annotations

from functools import lru_cache
from decimal import Decimal
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the local single-tenant synthetic-only backend."""

    model_config = SettingsConfigDict(
        env_file=(Path(__file__).resolve().parents[3] / '.env.local', '.env'),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Indian Bank Statement Ledger API"
    api_prefix: str = "/api/v1"
    database_url: str = Field(
        default="postgresql+psycopg://ledger:ledger_local_dev_only@127.0.0.1:5432/fintech_ledger",
        description="PostgreSQL connection URL (local synthetic development default).",
    )
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    max_data_rows: int = Field(default=50_000, gt=0)
    ingestion_timeout_seconds: int = Field(default=30, gt=0)
    log_level: str = "INFO"
    low_balance_threshold: Decimal | None = Field(default=None, ge=0)

    @field_validator("database_url", mode="before")
    @classmethod
    def use_psycopg3_driver(cls, value: object) -> object:
        """Map standard PostgreSQL URLs to the psycopg 3 SQLAlchemy dialect."""
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return "postgresql+psycopg://" + value[len("postgres://") :]
            if value.startswith("postgresql://"):
                return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings."""
    return Settings()
