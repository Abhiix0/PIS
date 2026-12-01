"""Application settings (env-driven).

Auth-related settings are introduced here as optional placeholders; Prompt 3.1
makes them required in production and enforces their presence at startup.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

AppEnv = Literal["local", "test", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: AppEnv = "local"

    # Database (used from Prompt 1.2 onward).
    database_url: str | None = Field(
        default=None, validation_alias=AliasChoices("database_url", "DATABASE_URL")
    )

    # CORS: comma-separated list of origins.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "tauri://localhost",
            "http://tauri.localhost",
            "http://localhost:5173",
        ],
        validation_alias=AliasChoices("cors_origins", "CORS_ORIGINS"),
    )

    # Request body size cap (bytes). Default 1 MiB.
    max_request_body_bytes: int = Field(
        default=1_048_576,
        validation_alias=AliasChoices("max_request_body_bytes", "MAX_REQUEST_BODY_BYTES"),
    )

    # Auth (placeholders; required in production from Prompt 3.1).
    auth_issuer: str | None = Field(
        default=None, validation_alias=AliasChoices("auth_issuer", "AUTH_ISSUER")
    )
    auth_audience: str | None = Field(
        default=None, validation_alias=AliasChoices("auth_audience", "AUTH_AUDIENCE")
    )
    auth_jwks_url: str | None = Field(
        default=None, validation_alias=AliasChoices("auth_jwks_url", "AUTH_JWKS_URL")
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v: object) -> object:
        if isinstance(v, str):
            parts = [o.strip() for o in v.split(",") if o.strip()]
            return parts
        return v

    @model_validator(mode="after")
    def _validate_non_local(self) -> Settings:
        # Wildcard CORS is never allowed outside the local/test environment.
        if self.app_env not in ("local", "test") and any(o == "*" for o in self.cors_origins):
            raise ValueError(
                "CORS_ORIGINS must not contain '*' outside the local/test environment."
            )
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


def get_settings() -> Settings:
    """Return a cached Settings instance (test code may construct its own)."""
    return Settings()
