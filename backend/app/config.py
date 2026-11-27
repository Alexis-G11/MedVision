"""Application settings, loaded from environment variables or backend/.env."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from typing import Annotated

from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- General -------------------------------------------------------------
    environment: str = Field(default="development", description="development | production")
    app_name: str = "MedVision AI API"
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["http://localhost:5173"])
    log_level: str = "INFO"

    # --- Supabase ------------------------------------------------------------
    supabase_url: str = ""
    # Server-only secret key (sb_secret_...) or the legacy service_role key.
    supabase_secret_key: str = ""
    # Only for projects still on the legacy HS256 shared JWT secret.
    supabase_jwt_secret: str = ""
    supabase_jwt_audience: str = "authenticated"
    storage_bucket: str = "analysis-images"
    signed_url_ttl_seconds: int = 3600

    # --- Uploads -------------------------------------------------------------
    max_upload_mb: int = 20
    allowed_image_types: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["image/png", "image/jpeg", "image/bmp", "image/webp", "image/tiff"]
    )

    # --- Models --------------------------------------------------------------
    model_store_dir: Path = BACKEND_DIR / "model_store"

    # --- AI assistant --------------------------------------------------------
    anthropic_api_key: str = ""
    assistant_model: str = "claude-sonnet-5-5"
    assistant_max_tokens: int = 1500

    # --- Rate limits (requests per minute, per user) ------------------------
    analyze_rate_per_minute: int = 20
    assistant_rate_per_minute: int = 20

    @field_validator("cors_origins", "allowed_image_types", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            text = value.strip()
            if text.startswith("["):
                return json.loads(text)
            return [item.strip() for item in text.split(",") if item.strip()]
        return value

    @field_validator("supabase_url")
    @classmethod
    def _strip_slash(cls, value: str) -> str:
        return value.rstrip("/")

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def supabase_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_secret_key)

    @property
    def jwt_issuer(self) -> str:
        return f"{self.supabase_url}/auth/v1"

    @property
    def jwks_url(self) -> str:
        return f"{self.supabase_url}/auth/v1/.well-known/jwks.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()
