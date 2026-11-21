from __future__ import annotations

from functools import lru_cache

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
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Free and self-hosted models only.
    llm_provider: str = "ollama"  # none | ollama | openai_compatible
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:7b-instruct"
    llm_timeout_s: float = 30.0
    daily_llm_requests: int = 200

    # Optional: verify provider-issued tokens directly (HS256) for /auth/session.
    provider_jwt_secret: str | None = None
    provider_jwt_issuer: str | None = None
    provider_jwt_audience: str | None = None

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
