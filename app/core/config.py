from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Sciqus Student & Course Management API"
    app_version: str = "1.0.0"

    # PostgreSQL DSN for asyncpg
    database_url: str = "postgresql://sciqus:sciqus_password@localhost:5432/student_course_db"
    db_pool_min_size: int = 2
    db_pool_max_size: int = 20
    db_command_timeout: float = 15.0

    # JWT Authentication
    jwt_secret: str = "sciqus-dev-jwt-secret-key-change-in-production-2026"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    # Startup lifecycle toggles
    auto_init_schema: bool = True
    seed_demo_data: bool = True

    @property
    def asyncpg_dsn(self) -> str:
        dsn = self.database_url
        if dsn.startswith("postgresql+asyncpg://"):
            return dsn.replace("postgresql+asyncpg://", "postgresql://", 1)
        if dsn.startswith("postgres://"):
            return dsn.replace("postgres://", "postgresql://", 1)
        return dsn


@lru_cache
def get_settings() -> Settings:
    return Settings()
