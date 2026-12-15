"""Application configuration.

All settings come from environment variables (12-factor) with safe development
defaults. Secrets MUST be provided via environment in production — the default
secret key is for local demonstration only and is flagged in the README.
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FICO_", env_file=".env", extra="ignore")

    app_name: str = "FICO API"
    version: str = "1.0.0"
    environment: str = "development"  # development | test | production

    # Database. Default is a local SQLite file for friction-free development.
    # In docker-compose production this is PostgreSQL (see infra/docker).
    database_url: str = "sqlite:///./fico.db"
    db_echo: bool = False
    auto_create_tables: bool = True  # dev convenience; production should use Alembic

    # Auth
    jwt_secret: str = "dev-only-secret-change-me-6f1c2b"  # pragma: allowlist secret
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    refresh_token_days: int = 14
    session_inactivity_hours: int = 12
    mfa_required_roles: str = "super_admin,state_admin"

    # Security
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    rate_limit_login_attempts: int = 10
    rate_limit_login_window_minutes: int = 15
    max_upload_mb: int = 10
    allowed_upload_mimetypes: str = "image/jpeg,image/png,image/webp"

    # Demonstration mode
    demo_mode: bool = True  # enables demo seed accounts; MUST be False in production
    demo_guard: bool = True  # refuses demo seeding when environment=production

    # Integrations (all optional; adapters degrade gracefully when unset)
    open_meteo_enabled: bool = True
    nasa_power_enabled: bool = True
    ollama_base_url: str = ""        # e.g. http://localhost:11434
    llm_base_url: str = ""           # OpenAI-compatible endpoint (optional)
    llm_api_key: str = ""            # pragma: allowlist secret
    llm_model: str = ""

    # Frontend origin for links embedded in notifications
    public_frontend_url: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
