from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV = str(Path(__file__).resolve().parent.parent / ".env")

INSECURE_SECRET_KEYS = {
    "",
    "secret",
    "change-me-in-production",
    "change-this-to-a-strong-random-secret-in-production",
    "dev-twiggy-genie-secret-key-change-in-prod",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(_BACKEND_ENV, ".env"), env_file_encoding="utf-8", extra="ignore")

    environment: str = "development"  # development | production
    database_url: str = "sqlite:///./twiggy_genie.db"
    secret_key: str = "dev-twiggy-genie-secret-key-change-in-prod"
    confirmation_ttl_seconds: int = 600

    # AI provider settings: mock | openai | gemini | anthropic
    ai_provider: str = "mock"
    ai_api_key: str = ""
    gemini_api_key: str = ""
    ai_model: str = ""
    ai_base_url: str = ""

    @property
    def resolved_ai_api_key(self) -> str:
        if self.ai_api_key.strip():
            return self.ai_api_key.strip()
        if self.ai_provider.lower().strip() == "gemini" and self.gemini_api_key.strip():
            return self.gemini_api_key.strip()
        return ""

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    mcp_allowed_hosts: str = "127.0.0.1:*,localhost:*,testserver"
    mcp_allowed_origins: str = "http://127.0.0.1:*,http://localhost:*,http://testserver"

    @property
    def cors_origin_list(self) -> List[str]:
        raw = self.cors_origins.strip()
        if raw == "*":
            return ["*"]
        return [o.strip() for o in raw.split(",") if o.strip()]

    @property
    def mcp_allowed_host_list(self) -> List[str]:
        return [h.strip() for h in self.mcp_allowed_hosts.split(",") if h.strip()]

    @property
    def mcp_allowed_origin_list(self) -> List[str]:
        return [o.strip() for o in self.mcp_allowed_origins.split(",") if o.strip()]

    def validate_production_security(self) -> None:
        if self.environment.lower().strip() == "production":
            key = self.secret_key.strip()
            if key in INSECURE_SECRET_KEYS or len(key) < 16:
                raise RuntimeError(
                    "Refusing to start in production with an insecure SECRET_KEY. "
                    "Set a strong random SECRET_KEY (>= 16 chars) in environment."
                )


@lru_cache
def get_settings() -> Settings:
    return Settings()
