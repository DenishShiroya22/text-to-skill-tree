import asyncio
import json
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.schemas.quiz_quality import OptionCheck, QuizDraft
from app.services.assessment_rules import (
    asserts_certainty,
    deterministic_issues,
    evidence_context,
    stronger_than_evidence,
)
from app.services.llm_service import LLMService
from app.services.provider_limits import ProviderWindow, rate_snapshot, seconds
from app.services.quiz_quality import _audit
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
from tests.test_quiz_quality import transport_for


@pytest.mark.parametrize(
    "unit,kind",
    [
        ("TPM", "tokens_per_minute"),
        ("TPD", "tokens_per_day"),
        ("RPM", "requests_per_minute"),
        ("RPD", "requests_per_day"),
    ],
)
def test_limit_classification_does_not_expose_provider_account_details(unit, kind):
    value = rate_snapshot(
        {
            "retry-after": "504",
            "x-ratelimit-remaining-requests": "912",
            "x-ratelimit-remaining-tokens": "8000",
        },
        {
            "error": {
                "message": (
                    f"Private org secret rate limit ({unit}): "
                    "Limit 200000, Used 198844, Requested 2321"
                )
            }
        },
    )
    assert value["kind"] == kind
    assert value["used"] == 198844
    assert value["retry_after_seconds"] == 504
    assert "secret" not in json.dumps(value)
    assert "Private" not in json.dumps(value)


@pytest.mark.parametrize(
    "text,kind",
    [("tokens per day", "tokens_per_day"), ("requests per minute", "requests_per_minute")],
)
def test_limit_unit_words_and_headers_are_distinguished(text, kind):
    assert rate_snapshot({}, {"error": {"message": text}})["kind"] == kind
    assert rate_snapshot({"x-ratelimit-remaining-requests": "0"})["kind"] == "requests_per_day"
    assert rate_snapshot({"x-ratelimit-remaining-tokens": "0"})["kind"] == "tokens_per_minute"
    assert rate_snapshot({})["kind"] == "unknown"


@pytest.mark.parametrize(
    "value,expected",
    [
        ("0", 0),
        ("2.5", 2.5),
        ("1m2.5s", 62.5),
        ("2ms", 0.002),
        ("-2", None),
        ("garbage", None),
        ("nan", None),
    ],
)
def test_retry_duration_parsing(value, expected):
    assert seconds(value) == expected


def test_http_date_retry_and_shared_window_expiration():
    assert 58 <= seconds(format_datetime(datetime.now(UTC) + timedelta(seconds=60))) <= 60
    now = [10.0]
    window = ProviderWindow(clock=lambda: now[0])
    window.observe(429, {"kind": "tokens_per_day", "retry_after_seconds": 504})
    assert window.wait() == 504
    now[0] += 504
    assert window.wait() == 0
    window.observe(200, {"kind": "unknown", "remaining_tokens": 1000, "limit_tokens": 8000})
    assert window.wait(2000) == 7.5
    now[0] += 7.5
    assert window.wait(2000) == 0


async def test_daily_limit_is_not_retried_and_other_requests_use_cached_cooldown():
    app, client = await live_client()
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(
            429,
            headers={"retry-after": "504"},
            json={
                "error": {
                    "message": (
                        "private org tokens per day (TPD): Limit 200000 Used 198844 Requested 2321"
                    )
                }
            },
        )

    async with client:
        with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
            first = await client.post("/api/quiz/generate", json={"text": SOURCE})
            second = await client.post("/api/quiz/generate", json={"text": SOURCE})
    assert first.status_code == second.status_code == 429
    assert first.headers["retry-after"] == "504"
    assert "daily token limit" in first.json()["error"]["message"]
    assert "daily token limit" in second.json()["error"]["message"]
    assert "private" not in first.text + second.text
    assert len(calls) == 1
    assert not app.state.quiz_store._quizzes


async def test_rate_retries_are_bounded_by_configuration():
    app, client = await live_client(
        Settings(_env_file=None, groq_api_key="test-only", provider_rate_retries=1)
    )
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(429, headers={"retry-after": "0"}, json={"error": {"message": "TPM"}})

    async with client:
        with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
            response = await client.post("/api/quiz/generate", json={"text": SOURCE})
    assert response.status_code == 429
    assert len(calls) == 2


class NumberResult(BaseModel):
    value: int


async def test_same_service_serializes_concurrent_provider_calls():
    service = LLMService(Settings(_env_file=None, groq_api_key="test-only"))
    active = 0
    peak = 0

    async def handler(request):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return httpx.Response(200, json=completion('{"value":1}'))

    with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
        results = await asyncio.gather(
            *(service._create(NumberResult, "Return a number.", "1", 100) for _ in range(3))
        )
    assert peak == 1
    assert [result.value for result in results] == [1, 1, 1]


async def test_http_budget_counts_structural_retries_and_stops_before_publication():
    app, client = await live_client(
        Settings(_env_file=None, groq_api_key="test-only", assessment_request_budget=4)
    )
    calls = []
    outputs = [analysis_payload(), draft_payload(), review_payload()]

    def handler(request):
        calls.append(request)
        if len(calls) == 2:
            return httpx.Response(200, json=completion("{}"))
        return httpx.Response(
            200, json=completion(provider_json(outputs.pop(0), json.loads(request.content)))
        )

    async with client:
        with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
            response = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "assessment_budget"
    assert len(calls) == 4
    assert not app.state.quiz_store._quizzes


@pytest.mark.parametrize(
    "claim,evidence",
    [
        ("A small step ensures convergence.", "A small step may make progress slow."),
        ("Vaccination guarantees protection.", "Vaccination can reduce the risk."),
        ("A lower price always increases revenue.", "A lower price may increase demand."),
        (
            "More rainfall inevitably improves yield.",
            "Rainfall can help crops under some conditions.",
        ),
    ],
)
def test_certainty_cannot_be_stronger_than_evidence_across_subjects(claim, evidence):
    assert stronger_than_evidence(claim, evidence)


@pytest.mark.parametrize(
    "text",
    [
        "There is no guarantee of success.",
        "This does not guarantee convergence.",
        "This may prevent one failure.",
        "The algorithm cannot guarantee success.",
    ],
)
def test_negated_and_qualified_certainty_is_not_an_unconditional_assertion(text):
    assert not asserts_certainty(text)


async def test_exact_phase25_unsupported_convergence_item_is_rejected_before_ai():
    fixture = json.loads(
        (Path(__file__).parents[1] / "evaluation/unsupported_guarantee.json").read_text(
            encoding="utf-8"
        )
    )
    question = QuizDraft.model_validate(fixture["draft"])
    assert "ensures convergence" in question.options[1].text
    assert any(
        "source_entailment" in issue
        for issue in deterministic_issues(question, [], fixture["source"])
    )
    llm = LLMService(Settings(_env_file=None, groq_api_key="test-only"))
    llm._create = AsyncMock(return_value=review_payload())
    result = await _audit(llm, fixture["source"], None, "medium", [question], [])
    assert 0 in result
    llm._create.assert_not_called()


def test_an_invented_support_quote_is_not_accepted_as_a_proof():
    with pytest.raises(ValidationError, match="copied verbatim"):
        OptionCheck.model_validate(
            {
                "id": "A",
                "verdict": "entailed",
                "reason": "Supported.",
                "evidence_quote": "A small step guarantees convergence.",
                "missing_assumptions": [],
            },
            context={"source": SOURCE},
        )


@pytest.mark.parametrize(
    "failure", ["missing_assumptions", "underdetermined", "necessary_not_sufficient"]
)
async def test_high_rubric_scores_do_not_override_option_entailment_failure(failure):
    review = review_payload()
    check = review.reviews[0].option_checks[0]
    check.verdict = "underdetermined"
    check.reason = (
        "The condition is necessary, not sufficient."
        if failure == "necessary_not_sufficient"
        else "The source leaves this possible."
    )
    if failure == "missing_assumptions":
        check.missing_assumptions = ["The operating conditions are not supplied."]
    llm = LLMService(Settings(_env_file=None, groq_api_key="test-only"))
    llm._create = AsyncMock(return_value=review)
    with patch("app.services.quiz_quality.secrets.SystemRandom") as random:
        random.return_value.shuffle.side_effect = lambda values: None
        result = await _audit(llm, SOURCE, None, "medium", draft_payload().questions, [])
    assert "source_entailment" in result[0]
    assert llm._create.await_count == 1


@pytest.mark.parametrize("repaired", [True, False])
async def test_semantic_rejection_repairs_only_rejected_slot_or_fails_safely(repaired):
    app, client = await live_client()
    bad = draft_payload()
    bad.questions[0].options[
        1
    ].text = "The negative gradient guarantees convergence for every model."
    replacement = draft_payload() if repaired else bad
    calls = []
    outputs = [analysis_payload(), bad, replacement]
    if repaired:
        outputs += [review_payload(), feedback_review_payload()]
    async with client:
        with patch(
            "app.services.llm_service.AsyncGroq",
            side_effect=mock_sdk(transport_for(outputs, calls)),
        ):
            response = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
    assert response.status_code == (200 if repaired else 422)
    assert len(calls) == (5 if repaired else 3)
    assert bool(app.state.quiz_store._quizzes) == repaired
    repaired_input = json.loads(calls[2]["messages"][1]["content"])
    assert "source_entailment" in str(repaired_input["repair_guidance"])


def test_context_selection_preserves_neighbouring_conditions_and_falls_back():
    paragraphs = [("Context " + str(i) + " " + "explanation " * 40 + ".") for i in range(12)]
    paragraphs[5] = "If the operating conditions hold, this rule may improve the result."
    source = "\n\n".join(paragraphs)
    subset = evidence_context(source, [paragraphs[5]])
    assert paragraphs[4] in subset and paragraphs[5] in subset and paragraphs[6] in subset
    assert paragraphs[0] not in subset
    assert evidence_context(source, ["Quote spans or is not located."]) == source
    paragraphs[-1] = "Exception: this rule applies only if the stated resource remains available."
    source = "\n\n".join(paragraphs)
    assert paragraphs[-1] in evidence_context(source, [paragraphs[5]])


def test_benchmark_stops_on_daily_or_cached_limit_without_another_live_case():
    from evaluation.assessment_benchmark import stop_for_cooldown

    assert stop_for_cooldown({"error": "provider_rate_limit", "http_events": []})
    assert stop_for_cooldown(
        {
            "http_events": [
                {"status": 429, "limits": {"kind": "tokens_per_day", "retry_after_seconds": 1}}
            ]
        }
    )
    assert not stop_for_cooldown(
        {
            "questions": [],
            "http_events": [
                {"status": 429, "limits": {"kind": "tokens_per_minute", "retry_after_seconds": 1}}
            ],
        }
    )
