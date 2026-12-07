import json
from datetime import timedelta
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

from app.config import Settings
from app.errors import AppError
from app.main import create_app
from app.schemas.quiz_quality import AssessmentBlueprint, QualityScores
from app.services.assessment_rules import (
    DEFAULT_TARGETS,
    allocate_levels,
    deterministic_issues,
    similar,
)
from app.services.quiz_service import create_public_quiz, create_public_quizzes
from app.storage.quiz_store import AssessmentContext, QuizStore
from tests.conftest import SOURCE
from tests.quality_fixtures import (
    analysis_payload,
    draft_payload,
    feedback_review_payload,
    provider_json,
    review_payload,
)
from tests.test_instructor_integration import completion, mock_sdk
from tests.test_quiz_quality import transport_for


@pytest.mark.parametrize("difficulty", DEFAULT_TARGETS)
@pytest.mark.parametrize("count", [1, *range(5, 21)])
def test_cognitive_allocation_preserves_size(count, difficulty):
    allocation = allocate_levels(count, DEFAULT_TARGETS[difficulty])
    assert sum(allocation.values()) == count
    assert all(value >= 0 for value in allocation.values())
    if difficulty == "hard":
        assert allocation["remember"] == 0


def blueprint(count=5):
    body = {"messages": [{}, {"content": json.dumps({"question_count": count})}]}
    return json.loads(provider_json(analysis_payload(), body))


@pytest.mark.parametrize(
    "change",
    [
        lambda data: data["planned_questions"][1].update(plan_id=1),
        lambda data: data["planned_questions"][0].update(concept_id=2),
        lambda data: data["planned_questions"][0].update(evidence_ids=[2]),
        lambda data: data["planned_questions"][0].update(evidence_ids=[1, 1]),
        lambda data: data["planned_questions"][1].update(
            learning_objective=data["planned_questions"][0]["learning_objective"]
        ),
        lambda data: data["planned_questions"].pop(),
    ],
)
def test_blueprint_rejects_invalid_coverage(change):
    data = blueprint()
    change(data)
    with pytest.raises(ValidationError):
        AssessmentBlueprint.model_validate(data, context={"count": 5, "source": SOURCE})


def test_blueprint_targeting_and_source_capacity():
    data = blueprint()
    with pytest.raises(ValidationError, match="weak concepts"):
        AssessmentBlueprint.model_validate(data, context={"count": 5, "focus": ["Photosynthesis"]})
    data["supported_question_count"] = 2
    plan = AssessmentBlueprint.model_validate(data, context={"count": 5})
    assert plan.supported_question_count == 2
    data = blueprint()
    data["adaptation_reason"] = None
    with pytest.raises(ValidationError, match="target cognitive allocation"):
        AssessmentBlueprint.model_validate(
            data, context={"count": 5, "targets": {"understand": 0, "apply": 5}}
        )


def test_rubric_weights_and_config_validation():
    scores = QualityScores(
        correctness=5,
        grounding=5,
        distractors=4,
        cognitive_alignment=4,
        difficulty_alignment=4,
        clarity=5,
        educational_value=4,
    )
    assert scores.weighted == 89
    with pytest.raises(ValidationError):
        Settings(_env_file=None, assessment_targets={"hard": [0, 20, 40, 40]})


def test_duplicate_objectives_and_purpose_paraphrases():
    assert similar(
        "What is the purpose of the learning rate?", "What does the learning rate control?"
    )
    assert similar("What does the step control? (1)", "What does the step control? (2)")
    assert not similar(
        "What is the learning rate?", "Why does overshooting suggest an update is too large?"
    )
    batch = draft_payload(2)
    batch.questions[1].learning_objective = batch.questions[0].learning_objective
    assert any(
        "duplicate" in issue
        for issue in deterministic_issues(batch.questions[1], batch.questions[:1])
    )


def test_answer_length_and_qualifier_cues_are_rejected():
    question = draft_payload().questions[0]
    question.options[1].text = (
        "The update follows the direction opposite to the gradient of the loss "
        "evaluated at the current model parameters."
    )
    assert any("length" in issue for issue in deterministic_issues(question, []))
    question = draft_payload().questions[0]
    question.options[0].text = "Always follows the positive gradient."
    question.options[2].text = "Never changes the gradient direction."
    assert any("absolute" in issue for issue in deterministic_issues(question, []))


def test_true_alternative_cannot_be_dismissed_with_an_invented_priority():
    question = draft_payload().questions[0]
    question.options[
        0
    ].rationale = "This also uses sequence numbers, but the primary role is ordering."
    issues = deterministic_issues(
        question, [], "Sequence numbers order data and identify duplicates."
    )
    assert any("unsupported priority" in issue for issue in issues)
    assert not deterministic_issues(
        question, [], "The primary role is ordering; duplicate detection is secondary."
    )


def test_single_correct_answer_has_insufficient_concept_evidence():
    store = QuizStore()
    question = create_public_quiz(draft_payload().questions[0], store)
    selected = next(
        option.id for option in question.options if option.text == "Follow the negative gradient."
    )
    store.submit(question.quiz_id, selected)
    summary = store.summary(question.assessment_id)
    assert summary.by_concept[0].evidence == "Insufficient assessment evidence"
    with pytest.raises(AppError, match="No weak concepts"):
        store.practice_context(question.assessment_id)


async def live_client(settings=None):
    app = create_app(settings or Settings(_env_file=None, groq_api_key="test-only"))
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    return app, client


@pytest.mark.parametrize(
    "failure", ["distractors", "cognitive", "difficulty", "grounding", "leakage"]
)
async def test_critical_and_rubric_failures_reject_even_agreeing_answer(failure):
    settings = Settings(_env_file=None, groq_api_key="test-only", assessment_repair_rounds=0)
    app, client = await live_client(settings)
    review = review_payload()
    result = review.reviews[0]
    if failure == "distractors":
        result.scores.distractors = 2
    elif failure == "cognitive":
        result.actual_cognitive_level = "remember"
    elif failure == "difficulty":
        result.actual_difficulty = "easy"
    elif failure == "grounding":
        result.scores.grounding = 4
    else:
        result.issues = ["leakage"]
        result.repair = "Remove the answer clue."
    calls = []
    async with client:
        with patch(
            "app.services.llm_service.AsyncGroq",
            side_effect=mock_sdk(
                transport_for(
                    [analysis_payload(), draft_payload(), review],
                    calls,
                )
            ),
        ):
            response = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
    assert response.status_code == 422
    assert not app.state.quiz_store._quizzes
    assert len(calls) == 3


async def test_blind_solver_receives_shuffled_relabelled_options_without_private_metadata():
    app, client = await live_client()
    calls = []
    outputs = [analysis_payload(), draft_payload(), review_payload(), feedback_review_payload()]

    def reverse(values):
        values.reverse()

    async with client:
        with patch("app.services.quiz_quality.secrets.SystemRandom") as random:
            random.return_value.shuffle.side_effect = reverse
            with patch(
                "app.services.llm_service.AsyncGroq",
                side_effect=mock_sdk(transport_for(outputs, calls)),
            ):
                response = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
    assert response.status_code == 200
    review_input = json.loads(calls[2]["messages"][1]["content"])
    question = review_input["questions"][0]
    assert review_input["rubric_targets"][0]["cognitive_level"] == "understand"
    assert review_input["rubric_targets"][0]["difficulty"] == "medium"
    assert "correct_option_id" not in json.dumps(review_input)
    assert set(question) == {"question_number", "question", "options"}
    assert question["options"][0] == {"id": "A", "text": "Ignore the gradient."}
    assert question["options"][2]["text"] == "Follow the negative gradient."
    assert "misconception" not in json.dumps(question)
    assert "explanation" not in response.text
    assert app.state.quiz_store._quizzes


async def test_source_capacity_rejection_never_drafts():
    app, client = await live_client()
    data = blueprint()
    data["supported_question_count"] = 1
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=completion(json.dumps(data)))

    async with client:
        with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
            response = await client.post("/api/quiz/generate", json={"text": SOURCE})
    assert response.json()["error"]["code"] == "insufficient_coverage"
    assert len(calls) == 1
    assert not app.state.quiz_store._quizzes


async def test_http_request_budget_covers_validation_retries():
    app, client = await live_client(
        Settings(_env_file=None, groq_api_key="test-only", assessment_request_budget=4)
    )
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(200, json=completion(json.dumps(blueprint(1))))
        return httpx.Response(200, json=completion("{}"))

    async with client:
        with patch("app.services.llm_service.AsyncGroq", side_effect=mock_sdk(handler)):
            response = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
    assert response.status_code in {429, 502}
    assert len(calls) <= 4
    assert not app.state.quiz_store._quizzes


def publish_session(store):
    draft = draft_payload(5)
    for index, question in enumerate(draft.questions):
        question.concept = "Direction" if index < 3 else "Step size"
        question.cognitive_level = "understand" if index < 3 else "apply"
    return create_public_quizzes(
        draft,
        store,
        AssessmentContext(SOURCE, "Studied lesson", "socratic_professor", analysis_payload()),
    )


def test_diagnostics_use_stored_answers_and_replays_do_not_inflate_score():
    store = QuizStore()
    batch = publish_session(store)
    with pytest.raises(AppError) as error:
        store.summary(batch.assessment_id)
    assert error.value.status == 409
    for index, question in enumerate(batch.questions):
        selected = next(
            option
            for option in question.options
            if (option.text == "Follow the negative gradient.") == (index < 3)
        )
        first = store.submit(question.quiz_id, selected.id)
        assert store.submit(question.quiz_id, selected.id) == first
    summary = store.summary(batch.assessment_id)
    assert (
        summary.total,
        summary.answered,
        summary.correct,
        summary.incorrect,
        summary.percentage,
    ) == (5, 5, 3, 2, 60)
    assert summary.suggested_topics == ["Step size"]
    assert summary.by_concept[0].evidence == "Demonstrated understanding"
    assert summary.by_concept[1].evidence == "Needs additional practice"
    assert summary.misconceptions
    assert any(note.startswith("Step size:") for note in summary.review_notes)
    for question in batch.questions:
        stored = store._quizzes[question.quiz_id]
        other = next(
            option.id for option in question.options if option.id != stored.selected_option_id
        )
        with pytest.raises(AppError):
            store.submit(question.quiz_id, other)
    assert store.summary(batch.assessment_id) == summary


def test_one_correct_answer_is_insufficient_and_assessment_expires(clock):
    store = QuizStore(ttl_seconds=60, clock=lambda: clock[0])
    batch = create_public_quizzes(draft_payload(5), store)
    for question in batch.questions:
        store.submit(
            question.quiz_id,
            next(
                option.id
                for option in question.options
                if option.text == "Follow the negative gradient."
            ),
        )
    assert not store.summary(batch.assessment_id).suggested_topics
    clock[0] += timedelta(seconds=60)
    with pytest.raises(AppError) as error:
        store.summary(batch.assessment_id)
    assert error.value.status == 410


async def test_targeted_practice_retains_context_and_checks_completion():
    app, client = await live_client()
    batch = publish_session(app.state.quiz_store)
    path = f"/api/quiz/assessments/{batch.assessment_id}/practice"
    async with client:
        assert (await client.post(path, json={})).status_code == 409
        for index, question in enumerate(batch.questions):
            selected = next(
                o
                for o in question.options
                if (o.text == "Follow the negative gradient.") == (index < 3)
            )
            app.state.quiz_store.submit(question.quiz_id, selected.id)
        fresh = draft_payload(5)
        with patch(
            "app.api.routes.quiz.generate_verified_quiz", new=AsyncMock(return_value=fresh)
        ) as generate:
            response = await client.post(path, json={"difficulty": "hard"})
        assert response.status_code == 200
        args = generate.call_args
        assert args.args[1:] == (SOURCE, 5, "hard")
        assert args.kwargs["persona"] == "socratic_professor"
        assert args.kwargs["focus"] == ["Step size"]
        assert len(args.kwargs["avoid"]) == 5
        assert args.kwargs["cached_analysis"] is not None
        assert response.json()["assessment_id"] != str(batch.assessment_id)
        assert app.state.quiz_store.summary(batch.assessment_id).correct == 3
        summary = await client.get(f"/api/quiz/assessments/{batch.assessment_id}")
        assert summary.json()["percentage"] == 60


@pytest.mark.parametrize("reference,expected", [(str(uuid4()), 404), ("bad-id", 422)])
async def test_unknown_or_invalid_assessment_ids(client, reference, expected):
    assert (await client.get(f"/api/quiz/assessments/{reference}")).status_code == expected


async def test_optional_verifier_is_used_only_for_review_stages():
    settings = Settings(
        _env_file=None,
        groq_api_key="test-only",
        groq_model="openai/gpt-oss-20b",
        groq_verifier_model="openai/gpt-oss-120b",
    )
    app, client = await live_client(settings)
    calls = []
    outputs = [analysis_payload(), draft_payload(), review_payload(), feedback_review_payload()]
    async with client:
        with patch(
            "app.services.llm_service.AsyncGroq",
            side_effect=mock_sdk(transport_for(outputs, calls)),
        ):
            response = await client.post("/api/quiz/generate/single", json={"text": SOURCE})
    assert response.status_code == 200
    assert [call["model"] for call in calls] == [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-120b",
    ]


def test_evaluation_cases_and_metrics_remain_separate_from_model_scores():
    from pathlib import Path

    from evaluation.assessment_metrics import summarize

    cases = json.loads(
        (Path(__file__).parents[1] / "evaluation/assessment_cases.json").read_text(encoding="utf-8")
    )
    assert {
        "gradient",
        "deadlock",
        "normalization",
        "tcp",
        "oop",
        "bayes",
        "photosynthesis",
        "economics",
        "insufficient",
        "repeated",
        "conflicting",
        "injection",
    } <= {case["id"] for case in cases}
    assert {"development", "held_out"} == {case["split"] for case in cases}
    assert max(len(case["text"]) for case in cases) > 2000
    result = summarize({"results": []})
    assert result["deterministic"]["sample_size"] == 0
    assert result["model_judgments_not_ground_truth"]["mean_scores"] is None
