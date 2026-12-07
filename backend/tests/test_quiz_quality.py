import json
from unittest.mock import patch

import httpx
import pytest
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app
from app.schemas.quiz_quality import ContentAnalysisSchema, DraftSelection
from tests.conftest import SOURCE
from tests.quality_fixtures import (
    EXPLANATION,
    OBJECTIVE,
    analysis_payload,
    draft_payload,
    feedback_review_payload,
    provider_json,
    review_payload,
)
from tests.test_instructor_integration import completion, mock_sdk


def test_analysis_requires_objectives_with_original_evidence():
    data = analysis_payload().model_dump()
    analysis = ContentAnalysisSchema.model_validate(
        data, context={"source": "# Heading\n" + SOURCE}
    )
    assert analysis.concepts[0].objective == OBJECTIVE
    data["concepts"][0]["evidence"] = "Unsupported words from a different source."
    with pytest.raises(ValidationError, match="copied verbatim"):
        ContentAnalysisSchema.model_validate(data, context={"source": SOURCE})
    data["concepts"] = []
    with pytest.raises(ValidationError, match="learning objective"):
        ContentAnalysisSchema.model_validate(data, context={"source": SOURCE})


@pytest.mark.parametrize(
    "change,reason",
    [
        (lambda q: q.update(evidence_ids=[2]), "numbered concepts"),
        (lambda q: q.update(concept_id=2), "numbered concepts"),
        (lambda q: q.update(evidence_ids=[1, 1]), "repeat evidence IDs"),
        (lambda q: q.update(correct_option_id="E"), "A.*B.*C.*D"),
        (lambda q: q["options"][0].update(id="B"), "one option each"),
        (lambda q: q["options"][0].update(text="FOLLOW THE NEGATIVE GRADIENT!"), "distinct"),
        (lambda q: q["options"][0].update(text="None of the above."), "all/none"),
    ],
)
def test_structural_and_evidence_checks(change, reason):
    data = json.loads(provider_json(draft_payload()))["questions"][0]
    change(data)
    with pytest.raises(ValidationError, match=reason):
        DraftSelection.model_validate(data, context={"concept_count": 1})


def transport_for(outputs, calls):
    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        assert body.get("tools") or body["response_format"]["type"] == "json_object"
        return httpx.Response(200, json=completion(provider_json(outputs.pop(0), body)))

    return handler


@pytest.fixture
async def quality_client():
    app = create_app(Settings(_env_file=None, groq_api_key="test-only"))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield app, client


@pytest.mark.parametrize(
    "bad_id,issues",
    [
        (["A", "B"], ["ambiguity"]),
        ([], ["grounding", "objective"]),
        (["B"], ["distractors", "weak_learning_value"]),
        (["A"], []),
    ],
)
async def test_independent_review_repairs_before_publishing(quality_client, bad_id, issues):
    app, client = quality_client
    first = draft_payload()
    fixed = draft_payload()
    fixed.questions[0].question = "Why does the update follow the negative gradient?"
    rejected = review_payload()
    rejected.reviews[0].defensible_option_ids = bad_id
    rejected.reviews[0].issues = issues
    rejected.reviews[
        0
    ].repair = "Distinguish the direction of descent from the direction of ascent."
    calls = []
    outputs = [
        analysis_payload(),
        first,
        rejected,
        fixed,
        review_payload(),
        feedback_review_payload(),
    ]
    with patch(
        "app.services.llm_service.AsyncGroq", side_effect=mock_sdk(transport_for(outputs, calls))
    ):
        response = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
    assert response.status_code == 200
    assert len(app.state.quiz_store._quizzes) == 1
    assert response.json()["question"] == (
        "Choose the answer supported by the notes. " + fixed.questions[0].question
    )
    assert len(calls) == 6
    review_input = json.loads(calls[2]["messages"][1]["content"])
    assert review_input["original_notes"] == [{"id": 1, "text": SOURCE}]
    assert "correct_option_id" not in review_input["questions"][0]
    assert "explanation" not in review_input["questions"][0]
    assert all("rationale" not in option for option in review_input["questions"][0]["options"])
    assert "repair_guidance" in json.loads(calls[3]["messages"][1]["content"])


async def test_retry_exhaustion_does_not_publish_any_questions(quality_client):
    app, client = quality_client
    app.state.llm_service.settings.assessment_max_attempts = 2
    app.state.llm_service.settings.assessment_repair_rounds = 1
    rejected = review_payload(5)
    rejected.reviews[2].issues = ["ambiguity"]
    rejected.reviews[2].repair = "Fix the ambiguous premise."
    calls = []
    still_rejected = review_payload()
    still_rejected.reviews[0].issues = ["ambiguity"]
    still_rejected.reviews[0].repair = "Fix the ambiguous premise."
    replacement = draft_payload()
    replacement.questions[0].question = "Which update rule agrees with the stated direction?"
    outputs = [
        analysis_payload(),
        draft_payload(5),
        rejected,
        feedback_review_payload(4),
        replacement,
        still_rejected,
    ]
    with patch(
        "app.services.llm_service.AsyncGroq", side_effect=mock_sdk(transport_for(outputs, calls))
    ):
        response = await client.post("/api/quiz/generate", json={"text": SOURCE})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "quiz_review_failed"
    assert "Fix the ambiguous" not in response.text
    assert not app.state.quiz_store._quizzes
    assert len(calls) == 6


async def test_repairs_only_failed_items_and_preserves_accepted_order(quality_client):
    _, client = quality_client
    first = draft_payload(5)
    rejected = review_payload(5)
    rejected.reviews[2].issues = ["ambiguity"]
    rejected.reviews[2].repair = "Specify the starting condition."
    fixed = draft_payload()
    fixed.questions[0].question = "Why does the update follow the negative gradient?"
    outputs = [
        analysis_payload(),
        first,
        rejected,
        feedback_review_payload(4),
        fixed,
        review_payload(),
        feedback_review_payload(),
    ]
    calls = []
    with patch(
        "app.services.llm_service.AsyncGroq",
        side_effect=mock_sdk(transport_for(outputs, calls)),
    ):
        response = await client.post("/api/quiz/generate", json={"text": SOURCE})
    assert response.status_code == 200
    repaired_input = json.loads(calls[4]["messages"][1]["content"])
    assert repaired_input["question_count"] == 1
    assert len(repaired_input["accepted_stems"]) == 4
    expected = [item.question for item in first.questions]
    expected[2] = fixed.questions[0].question
    assert [
        item["question"].removeprefix("Choose the answer supported by the notes. ")
        for item in response.json()["questions"]
    ] == expected


async def test_feedback_rejection_blocks_otherwise_correct_question(quality_client):
    app, client = quality_client
    bad = draft_payload()
    bad.questions[0].explanation = "The update follows the positive gradient."
    rejected = feedback_review_payload(repair="The explanation reverses the update direction.")
    outputs = [
        analysis_payload(),
        bad,
        review_payload(),
        rejected,
        draft_payload(),
        review_payload(),
        feedback_review_payload(),
    ]
    calls = []
    with patch(
        "app.services.llm_service.AsyncGroq",
        side_effect=mock_sdk(transport_for(outputs, calls)),
    ):
        response = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
    assert response.status_code == 200
    assert len(calls) == 7
    assert len(app.state.quiz_store._quizzes) == 1
    private = next(iter(app.state.quiz_store._quizzes.values())).feedback
    assert private and private.explanation == EXPLANATION


async def test_insufficient_source_stops_after_analysis(quality_client):
    app, client = quality_client
    analysis = analysis_payload()
    analysis.source_sufficient = False
    calls = []
    with patch(
        "app.services.llm_service.AsyncGroq", side_effect=mock_sdk(transport_for([analysis], calls))
    ):
        response = await client.post("/api/quiz/generate", json={"text": SOURCE})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "insufficient_source"
    assert not app.state.quiz_store._quizzes
    assert len(calls) == 1


@pytest.mark.parametrize("difficulty,correct", [("easy", True), ("hard", False)])
async def test_single_question_contract_and_private_feedback(quality_client, difficulty, correct):
    _, client = quality_client
    calls = []
    outputs = [
        analysis_payload(),
        draft_payload(difficulty=difficulty),
        review_payload(difficulty=difficulty),
        feedback_review_payload(),
    ]
    with patch(
        "app.services.llm_service.AsyncGroq", side_effect=mock_sdk(transport_for(outputs, calls))
    ):
        response = await client.post(
            "/api/quiz/generate/single",
            json={
                "text": SOURCE,
                "difficulty": difficulty,
            },
        )
    assert response.status_code == 200
    question = response.json()
    assert set(question) == {"quiz_id", "question", "options", "difficulty", "assessment_id"}
    assert len(question["options"]) == 4
    assert all(set(option) == {"id", "text"} for option in question["options"])
    assert EXPLANATION not in response.text
    assert question["difficulty"] == difficulty
    selected = next(
        option
        for option in question["options"]
        if (option["text"] == "Follow the negative gradient.") is correct
    )
    graded = await client.post(
        "/api/quiz/submit",
        json={
            "quiz_id": question["quiz_id"],
            "selected_option_id": selected["id"],
        },
    )
    assert graded.json()["is_correct"] is correct
    assert graded.json()["explanation"] == EXPLANATION
    assert ("selected_option_rationale" in graded.json()) is not correct
    assert ("takeaway" in graded.json()) is not correct
    assert len(calls) == 4


@pytest.mark.parametrize("path", ["/api/quiz/generate", "/api/quiz/generate/single"])
async def test_invalid_difficulty_rejected_before_provider(client, app, path):
    response = await client.post(path, json={"text": SOURCE, "difficulty": "expert"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_difficulty"
    app.state.llm_service.generate.assert_not_called()


async def test_short_rate_limit_is_retried_without_restarting_pipeline(quality_client):
    _, client = quality_client
    calls = []
    successful = transport_for(
        [analysis_payload(), draft_payload(), review_payload(), feedback_review_payload()], calls
    )
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1
        if attempts in (2, 3):
            return httpx.Response(
                429,
                headers={"retry-after": "0"},
                json={"error": {"message": "Private provider rate limit details"}},
            )
        return successful(request)

    with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
        response = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
    assert response.status_code == 200
    assert attempts == 6
    assert len(calls) == 4


async def test_second_repair_keeps_four_verified_questions(quality_client):
    app, client = quality_client
    original = draft_payload(5)
    rejected = review_payload(5)
    rejected.reviews[2].issues = ["ambiguity"]
    rejected.reviews[2].repair = "State the initial condition explicitly."
    first_fix = draft_payload()
    first_fix.questions[0].question = "Which update follows the stated loss-reduction rule?"
    still_rejected = review_payload()
    still_rejected.reviews[0].issues = ["ambiguity"]
    still_rejected.reviews[0].repair = "Ask about the direction explicitly."
    final_fix = draft_payload()
    final_fix.questions[0].question = "Which parameter direction is supported by the stated rule?"
    outputs = [
        analysis_payload(),
        original,
        rejected,
        feedback_review_payload(4),
        first_fix,
        still_rejected,
        final_fix,
        review_payload(),
        feedback_review_payload(),
    ]
    calls = []
    with patch(
        "app.services.llm_service.AsyncGroq", side_effect=mock_sdk(transport_for(outputs, calls))
    ):
        response = await client.post("/api/quiz/generate", json={"text": SOURCE})
    assert response.status_code == 200
    assert len(app.state.quiz_store._quizzes) == 5
    assert len(calls) == 9
    for call in (calls[4], calls[6]):
        data = json.loads(call["messages"][1]["content"])
        assert data["question_count"] == 1
        assert len(data["accepted_stems"]) == 4
    expected = [q.question for q in original.questions]
    expected[2] = final_fix.questions[0].question
    assert [
        q["question"].removeprefix("Choose the answer supported by the notes. ")
        for q in response.json()["questions"]
    ] == expected
