from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )
    hosted: bool = False
    receipt_secret: SecretStr | None = None
    receipt_ttl_seconds: int = Field(1800, ge=60, le=86400)
    upstash_redis_rest_url: str = ""
    upstash_redis_rest_token: SecretStr | None = None
    trust_proxy_headers: bool = False
    log_level: str = "INFO"
    app_name: str = "NyayaSetu AI"
    app_env: Literal["development", "testing", "production"] = "development"
    app_host: str = "127.0.0.1"
    app_port: int = Field(8000, ge=1, le=65535)
    database_url: str = "sqlite:///./storage/database/nyayasetu.db"
    storage: Path = ROOT / "storage"
    ai_provider: str = "openai"
    ai_model: str = ""
    gemini_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    enable_ai: bool = False
    embedding_model: Path | None = None
    whatsapp_access_token: SecretStr | None = None
    whatsapp_phone_number_id: str = ""
    whatsapp_verify_token: SecretStr | None = None
    meta_app_secret: SecretStr | None = None
    graph_version: str = ""
    enable_whatsapp: bool = False

    def resolved_database_url(self) -> str:
        """Keep default SQLite path aligned with cfg.storage regardless of cwd."""
        if self.database_url == "sqlite:///./storage/database/nyayasetu.db":
            return f"sqlite:///{(self.storage / 'database' / 'nyayasetu.db').as_posix()}"
        return self.database_url
