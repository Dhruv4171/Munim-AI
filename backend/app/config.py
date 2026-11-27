from __future__ import annotations

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_prefix="MUNIM_",
        extra="ignore",
    )

    env: str = "dev"

    database_url: str = "postgresql://munim_app:munim_dev_password@localhost:5432/munim"

    session_secret: str = "dev-only-change-me-32-chars-minimum"
    session_ttl_hours: int = 72
    cookie_name: str = "munim_session"
    cookie_secure: bool = False
    allowed_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000"
    )

    # Free and self-hosted models only.
    llm_provider: str = "ollama"  # none | ollama | openai_compatible
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "deepseek-r1:1.5b"
    llm_timeout_s: float = 120.0
    daily_llm_requests: int = 200
    record_chats: bool = False

    # Optional: verify provider-issued tokens directly (HS256) for /auth/session.
    provider_jwt_secret: str | None = None
    provider_jwt_issuer: str | None = None
    provider_jwt_audience: str | None = None

    db_pool_min: int = 1
    db_pool_max: int = 10

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @model_validator(mode="after")
    def _check_secrets(self) -> "Settings":
        _default = "dev-only-change-me-32-chars-minimum"
        if self.env != "dev" and self.session_secret == _default:
            raise ValueError(
                "MUNIM_SESSION_SECRET must be changed from the default value "
                "before running in a non-dev environment."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
