import json
from unittest.mock import patch

import httpx
import pytest
from pydantic import ValidationError

from app.config import Settings
from app.errors import AppError
from app.schemas.quiz_quality import EvidenceBlueprint
from app.services.assessment_checkpoint import Checkpoints
from app.services.assessment_rules import source_passages
from app.services.llm_service import LLMService
from app.services.provider_limits import ProviderWindow
from tests.conftest import SOURCE
from tests.quality_fixtures import (
    analysis_payload,
    draft_payload,
    feedback_review_payload,
    provider_json,
    review_payload,
)
from tests.test_assessment_engine import live_client
from tests.test_instructor_integration import completion, mock_sdk


@pytest.mark.parametrize("interrupted", [1, 2, 3])
async def test_short_limit_resumes_validated_stages_without_repeating_requests(interrupted):
    app, client = await live_client(
        Settings(_env_file=None, groq_api_key="test-only", provider_rate_retries=0)
    )
    outputs = [analysis_payload(), draft_payload(), review_payload(), feedback_review_payload()]
    completed = 0
    paused = False
    calls = []

    def handler(request):
        nonlocal completed, paused
        body = json.loads(request.content)
        calls.append(body)
        if completed == interrupted and not paused:
            paused = True
            return httpx.Response(
                429, headers={"retry-after": "27"}, json={"error": {"message": "TPM"}}
            )
        output = outputs[completed]
        completed += 1
        return httpx.Response(200, json=completion(provider_json(output, body)))

    async with client:
        with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
            first = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
            assert first.status_code == 429
            assert len(calls) == interrupted + 1
            assert not app.state.quiz_store._quizzes
            assert len(app.state.llm_service.checkpoints.items) == 1
            for window in app.state.llm_service._windows.values():
                window.blocked_until = 0
            second = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
    assert second.status_code == 200
    assert len(calls) == 5  # Four successful stages and the one actual 429.
    assert not app.state.llm_service.checkpoints.items
    assert "correct_option_id" not in second.text and "explanation" not in second.text


async def test_resuming_does_not_reset_the_total_http_budget():
    app, client = await live_client(
        Settings(
            _env_file=None,
            groq_api_key="test-only",
            provider_rate_retries=0,
            assessment_request_budget=4,
        )
    )
    outputs = [analysis_payload(), draft_payload(), review_payload()]
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        if len(calls) == 4:
            return httpx.Response(
                429, headers={"retry-after": "27"}, json={"error": {"message": "TPM"}}
            )
        return httpx.Response(200, json=completion(provider_json(outputs.pop(0), body)))

    async with client:
        with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
            assert (
                await client.post("/api/quiz/generate/single", json={"text": SOURCE})
            ).status_code == 429
            for window in app.state.llm_service._windows.values():
                window.blocked_until = 0
            second = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "assessment_budget"
    assert len(calls) == 4
    assert not app.state.quiz_store._quizzes
    assert not app.state.llm_service.checkpoints.items


async def test_changed_source_does_not_reuse_another_pending_blueprint():
    app, client = await live_client(
        Settings(_env_file=None, groq_api_key="test-only", provider_rate_retries=0)
    )
    calls = []
    paused = False

    def handler(request):
        nonlocal paused
        body = json.loads(request.content)
        calls.append(body)
        data = json.loads(body["messages"][1]["content"])
        if "cognitive_targets" in data:
            output = analysis_payload()
        elif "plans" in data:
            if not paused:
                paused = True
                return httpx.Response(
                    429, headers={"retry-after": "27"}, json={"error": {"message": "TPM"}}
                )
            output = draft_payload()
        elif "correct_option_id" in data["questions"][0]:
            output = feedback_review_payload()
        else:
            output = review_payload()
        return httpx.Response(200, json=completion(provider_json(output, body)))

    async with client:
        with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
            await client.post("/api/quiz/generate/single", json={"text": SOURCE})
            for window in app.state.llm_service._windows.values():
                window.blocked_until = 0
            result = await client.post(
                "/api/quiz/generate/single",
                json={"text": SOURCE + "\n\nA different paragraph changes the studied material."},
            )
    assert result.status_code == 200
    assert (
        sum("cognitive_targets" in json.loads(call["messages"][1]["content"]) for call in calls)
        == 2
    )


def test_checkpoints_expire_and_have_bounded_capacity():
    now = [0]
    store = Checkpoints(ttl=5, capacity=1, clock=lambda: now[0])
    first = store.get("first")
    assert store.get("first") is first
    assert store.get("second") is not first
    now[0] = 6
    assert store.get("first") is not first


def test_indexed_evidence_is_exact_and_unknown_ids_are_rejected():
    from tests.test_assessment_engine import blueprint

    data = blueprint(1)
    for concept in data["concepts"]:
        concept.pop("evidence")
        concept["evidence_id"] = 1
    for plan in data["planned_questions"]:
        plan.pop("evidence_ids")
        plan["supporting_concept_ids"] = []
    context = {"source": SOURCE, "passages": [SOURCE], "count": 1}
    wire = EvidenceBlueprint.model_validate(data, context=context)
    assert wire.hydrate(context).concepts[0].evidence == SOURCE
    data["concepts"][0]["evidence_id"] = 2
    with pytest.raises(ValidationError, match="passage ID"):
        EvidenceBlueprint.model_validate(data, context=context)


def test_partition_preserves_all_source_text_in_bounded_exact_spans():
    source = (
        "A long source sentence with meaningful details. " * 40
    ) + "\n\nA qualification ends it."
    passages = source_passages(source)
    assert " ".join(" ".join(passages).split()) == " ".join(source.split())
    assert all(passage in source and len(passage) <= 480 for passage in passages)


async def test_token_estimate_does_not_fabricate_a_rate_limit():
    from tests.test_assessment_reliability import NumberResult

    service = LLMService(
        Settings(_env_file=None, groq_api_key="test-only", provider_max_wait_seconds=0)
    )
    window = ProviderWindow()
    window.observe(200, {"remaining_tokens": 0, "limit_tokens": 8000})
    service._windows[service.settings.groq_model] = window
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=completion('{"value":1}'))

    with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
        result = await service._create(NumberResult, "Return a number.", "1", 100)
    assert result.value == 1
    assert len(calls) == 1


async def test_actual_provider_cooldown_is_still_enforced():
    from tests.test_assessment_reliability import NumberResult

    service = LLMService(
        Settings(_env_file=None, groq_api_key="test-only", provider_max_wait_seconds=0)
    )
    window = ProviderWindow()
    window.observe(429, {"kind": "tokens_per_minute", "retry_after_seconds": 27})
    service._windows[service.settings.groq_model] = window
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=completion('{"value":1}'))

    with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
        with pytest.raises(AppError) as failed:
            await service._create(NumberResult, "Return a number.", "1", 100)
    assert failed.value.code == "provider_rate_limit"
    assert failed.value.retry_after == 27
    assert not calls


async def test_structural_retry_keeps_constraints_without_replaying_rejected_output():
    from tests.test_assessment_reliability import NumberResult

    service = LLMService(Settings(_env_file=None, groq_api_key="test-only"))
    calls = []

    def handler(request):
        calls.append(json.loads(request.content))
        output = (
            '{"value":"private-rejected-response-marker"}' if len(calls) == 1 else '{"value":1}'
        )
        return httpx.Response(200, json=completion(output))

    with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
        result = await service._create(NumberResult, "Return a number.", "1", 100)
    assert result.value == 1
    assert len(calls) == 2
    retry = calls[1]["messages"]
    assert not any(message["role"] == "assistant" for message in retry)
    assert "private-rejected-response-marker" not in json.dumps(retry)
    assert '"field": ["value"]' in retry[0]["content"]
    assert "int_type" in retry[0]["content"]
    assert retry[1]["content"] == "1"
