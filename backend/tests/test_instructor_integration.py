"""Exercise the actual SDK and Instructor parser with in-memory HTTP responses."""

import asyncio
import inspect
import json
from unittest.mock import patch

import httpx
import pytest
from groq import AsyncGroq

from app.config import Settings
from app.errors import AppError
from app.main import create_app
from app.services.llm_service import LLMService
from tests.conftest import SOURCE
from tests.quality_fixtures import (
    analysis_payload,
    draft_payload,
    feedback_review_payload,
    provider_json,
    review_payload,
)


def completion(content: str, tool_name: str | None = None) -> dict:
    message = {"role": "assistant", "content": content}
    if tool_name:
        message = {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call-test",
                    "type": "function",
                    "function": {
                        "name": tool_name,
                        "arguments": content,
                    },
                }
            ],
        }
    return {
        "id": "chat-test",
        "object": "chat.completion",
        "created": 1,
        "model": "openai/gpt-oss-20b",
        "choices": [
            {
                "index": 0,
                "message": message,
                "finish_reason": "tool_calls" if tool_name else "stop",
            }
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
    }


async def run_with_transport(handler, settings=None):
    settings = settings or Settings(_env_file=None, groq_api_key="test-only")
    with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
        return await LLMService(settings).generate(SOURCE)


def mock_sdk(handler):
    async def adapted(request):
        response = handler(request)
        if inspect.isawaitable(response):
            response = await response
        body = json.loads(request.content)
        try:
            user_data = json.loads(body["messages"][1]["content"])
            indexed = isinstance(user_data, dict) and isinstance(
                user_data.get("original_notes"), list
            )
        except ValueError:
            indexed = False
        if response.is_success and (body.get("tools") or indexed):
            result = response.json()
            name = (
                body["tools"][0]["function"]["name"] if body.get("tools") else "EvidenceBlueprint"
            )
            message = result.get("choices", [{}])[0].get("message", {})
            if not message.get("tool_calls") and isinstance(message.get("content"), str):
                content = message["content"]
                if name == "EvidenceBlueprint":
                    try:
                        data = json.loads(content)
                        passages = json.loads(body["messages"][1]["content"])["original_notes"]
                        for concept in data.get("concepts", []):
                            if "evidence" in concept:
                                quote = concept.pop("evidence")
                                concept["evidence_id"] = next(
                                    (item["id"] for item in passages if item["text"] == quote),
                                    len(passages) + 1,
                                )
                        for plan in data.get("planned_questions", []):
                            if "evidence_ids" in plan:
                                plan.pop("evidence_ids")
                        content = json.dumps(data)
                    except (ValueError, KeyError, TypeError):
                        pass
                return httpx.Response(
                    response.status_code,
                    headers=response.headers,
                    json=completion(content, name if body.get("tools") else None),
                )
        return response

    def create(**kwargs):
        return AsyncGroq(
            api_key="test-only",
            max_retries=0,
            http_client=httpx.AsyncClient(
                transport=httpx.MockTransport(adapted),
                event_hooks=kwargs["http_client"].event_hooks,
            ),
        )

    return create


async def test_real_instructor_and_sdk_validate_quiz():
    requests = []
    outputs = [analysis_payload(), draft_payload(5), review_payload(5), feedback_review_payload(5)]

    def handler(request):
        body = json.loads(request.content)
        requests.append(body)
        assert body["model"] == "openai/gpt-oss-120b"
        assert body["temperature"] == (0 if len(requests) >= 3 else 0.2)
        assert body["reasoning_effort"] == ("medium" if len(requests) == 2 else "low")
        assert body["response_format"]["type"] == "json_object"
        assert SOURCE in str(body["messages"])
        return httpx.Response(200, json=completion(provider_json(outputs.pop(0), body)))

    generated = await run_with_transport(
        handler, Settings(_env_file=None, groq_api_key="test-only")
    )
    assert [q.question for q in generated.questions] == [
        "Choose the answer supported by the notes. " + q.question
        for q in draft_payload(5).questions
    ]
    assert generated.analysis is not None
    assert len(requests) == 4


@pytest.mark.parametrize(
    "content",
    [
        "not JSON",
        json.dumps(
            {
                "question": "What?",
                "correct_answer": "yes",
                "distractors": ["YES", "no", "maybe"],
            }
        ),
    ],
)
async def test_real_instructor_retries_then_rejects_invalid_output(content):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=completion(content))

    with pytest.raises(AppError) as error:
        await run_with_transport(handler)
    assert error.value.status == 502
    assert len(calls) == 2


@pytest.mark.parametrize("status,expected", [(401, 503), (429, 429), (500, 503)])
async def test_real_sdk_errors_preserve_status_through_instructor(status, expected):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status, json={"error": {"message": "private provider detail"}})

    with pytest.raises(AppError) as error:
        await run_with_transport(handler)
    assert error.value.status == expected
    assert "private" not in error.value.message
    assert 1 <= len(calls) <= 2


async def test_total_generation_deadline():
    async def handler(request):
        await asyncio.sleep(1)
        return httpx.Response(200, json={})

    settings = Settings(_env_file=None, groq_api_key="test-only", generation_deadline_seconds=0.01)
    with pytest.raises(AppError) as error:
        await run_with_transport(handler, settings)
    assert error.value.status == 504


async def test_unavailable_model_gives_configuration_feedback():
    def handler(request):
        return httpx.Response(
            404,
            json={
                "error": {
                    "message": "private provider details",
                    "code": "model_not_found",
                }
            },
        )

    with pytest.raises(AppError) as error:
        await run_with_transport(handler)
    assert error.value.status == 503
    assert error.value.code == "provider_model_unavailable"
    assert "GROQ_MODEL" in error.value.message
    assert "private" not in error.value.message


async def test_api_to_instructor_to_store_and_grading_round_trip():
    calls = []
    outputs = [analysis_payload(), draft_payload(5), review_payload(5), feedback_review_payload(5)]

    def handler(request):
        calls.append(request)
        body = json.loads(request.content)
        return httpx.Response(200, json=completion(provider_json(outputs.pop(0), body)))

    settings = Settings(_env_file=None, groq_api_key="test-only")
    app = create_app(settings)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
            generated = await client.post("/api/quiz/generate", json={"text": SOURCE})
        assert generated.status_code == 200
        assert "correct_answer" not in generated.text
        assert "correct_option_id" not in generated.text
        assert len(generated.json()["questions"]) == 5
        quiz = generated.json()["questions"][0]
        assert len(quiz["options"]) == 4
        correct = next(o for o in quiz["options"] if o["text"] == "Follow the negative gradient.")
        graded = await client.post(
            "/api/quiz/submit",
            json={
                "quiz_id": quiz["quiz_id"],
                "selected_option_id": correct["id"],
            },
        )
        assert graded.status_code == 200
        assert graded.json()["is_correct"] is True
        assert graded.json()["correct_option_id"] == correct["id"]
    assert len(calls) == 4
