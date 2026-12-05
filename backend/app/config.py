from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "openai/gpt-oss-20b"
    frontend_origin: str = "http://localhost:5173"
    quiz_ttl_seconds: int = Field(default=1800, ge=1, le=86400)
    quiz_store_capacity: int = Field(default=1000, ge=1, le=10000)
    lesson_ttl_seconds: int = Field(default=1800, ge=1, le=86400)
    lesson_store_capacity: int = Field(default=200, ge=1, le=2000)
    provider_timeout_seconds: float = Field(default=20, gt=0, le=60)
    generation_deadline_seconds: float = Field(default=45, gt=0, le=120)
    quiz_deadline_seconds: float = Field(default=90, gt=0, le=120)

    @property
    def cors_origins(self) -> list[str]:
        origins = [self.frontend_origin]
        parts = urlsplit(self.frontend_origin)
        # Vite's loopback address and localhost refer to the same local frontend.
        if parts.hostname in {"localhost", "127.0.0.1"}:
            alias = "127.0.0.1" if parts.hostname == "localhost" else "localhost"
            port = f":{parts.port}" if parts.port is not None else ""
            origins.append(f"{parts.scheme}://{alias}{port}")
        return origins

    @field_validator("groq_model")
    @classmethod
    def strip_model(cls, value: str) -> str:
        return value.strip()

    @field_validator("frontend_origin")
    @classmethod
    def explicit_origin(cls, value: str) -> str:
        parts = urlsplit(value)
        try:
            _ = parts.port
        except ValueError as exc:
            raise ValueError("FRONTEND_ORIGIN must contain a valid port") from exc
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
