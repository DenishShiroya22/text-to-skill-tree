from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "llama-3.3-70b-versatile"
    frontend_origin: str = "http://localhost:5173"
    quiz_ttl_seconds: int = Field(default=1800, ge=1, le=86400)
    quiz_store_capacity: int = Field(default=1000, ge=1, le=10000)
    provider_timeout_seconds: float = Field(default=20, gt=0, le=60)
    generation_deadline_seconds: float = Field(default=45, gt=0, le=120)

    @field_validator("groq_model")
    @classmethod
    def strip_model(cls, value: str) -> str:
        return value.strip()

    @field_validator("frontend_origin")
    @classmethod
    def explicit_origin(cls, value: str) -> str:
        from urllib.parse import urlsplit

        parts = urlsplit(value)
        if (
            parts.scheme not in {"http", "https"}
            or not parts.netloc
            or parts.path not in {"", "/"}
            or parts.query
            or parts.fragment
            or parts.username
            or "*" in value
        ):
            raise ValueError("FRONTEND_ORIGIN must be one explicit HTTP(S) origin")
        return value.rstrip("/")
