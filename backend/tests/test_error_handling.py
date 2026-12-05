import json
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from groq import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    RateLimitError,
)
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app
from app.schemas.quiz import QuizSchema
from app.services.llm_service import LLMService
from tests.conftest import SOURCE


def status_error(kind, status):
    return kind(
        "sensitive provider error",
        response=httpx.Response(status, request=httpx.Request("POST", "https://api.groq.com")),
        body=None,
    )


def validation_error():
    try:
        QuizSchema.model_validate({})
    except ValidationError as error:
        return error


@pytest.mark.parametrize(
    "error,status,code",
    [
        (APITimeoutError(request=httpx.Request("POST", "https://test")), 504, "provider_timeout"),
        (TimeoutError(), 504, "provider_timeout"),
        (
            APIConnectionError(request=httpx.Request("POST", "https://test")),
            503,
            "provider_unavailable",
        ),
        (status_error(AuthenticationError, 401), 503, "provider_authentication"),
        (status_error(RateLimitError, 429), 429, "provider_rate_limit"),
        (status_error(InternalServerError, 500), 503, "provider_unavailable"),
        (status_error(BadRequestError, 400), 502, "provider_response"),
        (validation_error(), 502, "invalid_quiz"),
        (json.JSONDecodeError("invalid", "?", 0), 502, "invalid_quiz"),
    ],
)
async def test_provider_failures_are_safe(client, app, error, status, code):
    app.state.llm_service = LLMService(Settings(_env_file=None, groq_api_key="test-only"))
    with patch("app.services.llm_service.instructor.from_groq") as instructor_client:
        instructor_client.return_value.chat.completions.create_with_completion = AsyncMock(
            side_effect=error
        )
        response = await client.post("/api/quiz/generate", json={"text": SOURCE})
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert "sensitive" not in response.text
    assert "test-only" not in response.text


@pytest.mark.parametrize("key,model", [("", "openai/gpt-oss-20b"), ("test-only", "")])
async def test_missing_configuration(key, model):
    app = create_app(Settings(_env_file=None, groq_api_key=key, groq_model=model))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get("/api/health")).status_code == 200
        response = await client.post("/api/quiz/generate", json={"text": SOURCE})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "missing_configuration"


async def test_unexpected_error(client, app):
    app.state.llm_service.generate.side_effect = RuntimeError("private text and credentials")
    response = await client.post("/api/quiz/generate", json={"text": SOURCE})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "private" not in response.text


async def test_malformed_json_and_unknown_route(client):
    response = await client.post(
        "/api/quiz/generate",
        content="{broken",
        headers={
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 422
    assert "error" in response.json()
    assert (await client.get("/missing")).json()["error"]["code"] == "http_error"
