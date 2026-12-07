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
    groq_model: str = "openai/gpt-oss-120b"
    frontend_origin: str = "http://localhost:5173"
    quiz_ttl_seconds: int = Field(default=1800, ge=1, le=86400)
    quiz_store_capacity: int = Field(default=1000, ge=1, le=10000)
    lesson_ttl_seconds: int = Field(default=1800, ge=1, le=86400)
    lesson_store_capacity: int = Field(default=200, ge=1, le=2000)
    provider_timeout_seconds: float = Field(default=20, gt=0, le=60)
    generation_deadline_seconds: float = Field(default=45, gt=0, le=120)
    quiz_deadline_seconds: float = Field(default=90, gt=0, le=120)
    groq_verifier_model: str | None = None
    provider_validation_retries: int = Field(default=1, ge=0, le=2)
    provider_rate_retries: int = Field(default=2, ge=0, le=2)
    provider_max_wait_seconds: float = Field(default=20, ge=0, le=30)
    assessment_max_attempts: int = Field(default=3, ge=1, le=3)
    assessment_repair_rounds: int = Field(default=2, ge=0, le=2)
    assessment_request_budget: int = Field(default=24, ge=4, le=40)
    assessment_max_output_tokens: int = Field(default=14000, ge=1000, le=20000)
    assessment_quality_threshold: float = Field(default=80, ge=0, le=100)
    assessment_min_correctness: int = Field(default=5, ge=4, le=5)
    assessment_min_distractors: int = Field(default=4, ge=3, le=5)
    assessment_targets: dict[str, list[int]] = Field(
        default_factory=lambda: {
            "easy": [40, 50, 10, 0],
            "medium": [10, 40, 40, 10],
            "hard": [0, 20, 40, 40],
        }
    )

    @field_validator("assessment_targets")
    @classmethod
    def valid_targets(cls, value: dict[str, list[int]]) -> dict[str, list[int]]:
        if set(value) != {"easy", "medium", "hard"} or any(
            len(weights) != 4
            or sum(weights) != 100
            or any(type(item) is not int or item < 0 for item in weights)
            for weights in value.values()
        ):
            raise ValueError("Each difficulty needs four nonnegative integer weights totalling 100")
        return value

    @field_validator("groq_verifier_model")
    @classmethod
    def verifier_model(cls, value: str | None) -> str | None:
        return value.strip() or None if value else None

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
