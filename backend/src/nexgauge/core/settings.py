"""Application settings (env-driven)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url

AppEnv = Literal["local", "test", "staging", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: AppEnv = "local"

    # Database.
    database_url: str | None = Field(
        default=None, repr=False, validation_alias=AliasChoices("database_url", "DATABASE_URL")
    )

    database_password: SecretStr | None = Field(default=None, exclude=True, repr=False)

    # CORS: comma-separated list of origins.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "tauri://localhost",
            "http://tauri.localhost",
            "http://localhost:1420",
            "http://127.0.0.1:1420",
        ],
        validation_alias=AliasChoices("cors_origins", "CORS_ORIGINS"),
    )

    # Request body size cap (bytes). Default 1 MiB.
    max_request_body_bytes: int = Field(
        default=1_048_576,
        validation_alias=AliasChoices("max_request_body_bytes", "MAX_REQUEST_BODY_BYTES"),
    )

    # OIDC provider settings. Protected routes fail closed when absent.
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
        if self.database_url and self.database_password is not None:
            url = make_url(self.database_url)
            self.database_url = url.set(
                password=self.database_password.get_secret_value()
            ).render_as_string(hide_password=False)
        # Wildcard CORS is never allowed outside the local/test environment.
        if self.app_env not in ("local", "test") and any(o == "*" for o in self.cors_origins):
            raise ValueError(
                "CORS_ORIGINS must not contain '*' outside the local/test environment."
            )
        auth_values = (self.auth_issuer, self.auth_audience, self.auth_jwks_url)
        if any(auth_values) and not all(auth_values):
            raise ValueError("AUTH_ISSUER, AUTH_AUDIENCE and AUTH_JWKS_URL must be set together.")
        if self.app_env in ("staging", "production"):
            if "cors_origins" not in self.model_fields_set:
                self.cors_origins = []
            if any(
                origin
                not in {"tauri://localhost", "http://tauri.localhost", "https://tauri.localhost"}
                and not origin.startswith("https://")
                for origin in self.cors_origins
            ):
                raise ValueError("Production CORS origins require HTTPS or a native Tauri origin.")
            if not self.database_url:
                raise ValueError("DATABASE_URL is required in production.")
            if not all(auth_values):
                raise ValueError("OIDC verification settings are required in production.")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


def get_settings() -> Settings:
    """Load settings from the environment and the working directory."""
    return Settings()
