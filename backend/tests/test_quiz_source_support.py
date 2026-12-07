from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.schemas.quiz_quality import (
    EvidenceBlueprint,
    ReferencedFeedbackReview,
    ReferencedQuizReview,
)
from app.services.assessment_rules import (
    scope_question,
    similar,
    source_passages,
    source_support_task,
)
from app.services.llm_service import LLMService, validation_hints
from app.services.provider_schema import provider_model
from app.services.quiz_quality import _audit, planned_difficulty
from tests.conftest import SOURCE
from tests.quality_fixtures import draft_payload, feedback_review_payload, review_payload


@pytest.mark.parametrize(
    "stem,explicit_support",
    [
        ("Which statement is supported by the notes?", True),
        ("Which explanation is supported by your passage?", True),
        (
            "A learner changes a step. "
            "Which conclusion about this scenario is supported by the notes?",
            True,
        ),
        ("According to the notes, which update decreases loss?", False),
        ("Which statement is not supported by the notes?", False),
        ("Which statement is supported by the notes? Which can guarantee convergence?", False),
    ],
)
def test_only_explicit_positive_support_criteria_are_recognized(stem, explicit_support):
    assert source_support_task(stem) is explicit_support


@pytest.mark.parametrize("explicit_support", [True, False])
async def test_unknown_alternative_only_fails_an_explicit_support_criterion(explicit_support):
    question = draft_payload().questions[0]
    if explicit_support:
        question.question = "Which explanation is supported by the notes?"
    review = review_payload()
    review.reviews[0].option_checks[0].verdict = "underdetermined"
    review.reviews[0].option_checks[0].evidence_quote = None
    review.reviews[0].option_checks[0].missing_assumptions = ["The notes do not establish this."]
    llm = LLMService(Settings(_env_file=None, groq_api_key="test-only"))
    llm._create = AsyncMock(side_effect=[review, feedback_review_payload()])
    with patch("app.services.quiz_quality.secrets.SystemRandom") as random:
        random.return_value.shuffle.side_effect = lambda values: None
        problems = await _audit(llm, SOURCE, None, "medium", [question], [])
    assert bool(problems) is not explicit_support
    assert llm._create.await_count == (2 if explicit_support else 1)


@pytest.mark.parametrize("failure", ["unsupported_key", "multiple_answers", "stronger_claim"])
async def test_support_selection_still_blocks_unverified_or_stronger_answers(failure):
    question = draft_payload().questions[0]
    question.question = "Which conclusion is supported by the notes?"
    review = review_payload()
    if failure == "unsupported_key":
        review.reviews[0].option_checks[1].verdict = "underdetermined"
        review.reviews[0].option_checks[1].evidence_quote = None
        review.reviews[0].defensible_option_ids = []
    elif failure == "multiple_answers":
        review.reviews[0].option_checks[0].verdict = "entailed"
        review.reviews[0].defensible_option_ids = ["A", "B"]
    else:
        question.options[1].text = "The negative gradient guarantees convergence for every model."
    llm = LLMService(Settings(_env_file=None, groq_api_key="test-only"))
    llm._create = AsyncMock(return_value=review)
    with patch("app.services.quiz_quality.secrets.SystemRandom") as random:
        random.return_value.shuffle.side_effect = lambda values: None
        problems = await _audit(llm, SOURCE, None, "medium", [question], [])
    assert problems
    assert llm._create.await_count <= 1


def test_inline_provider_schema_keeps_reference_validation_and_useful_safe_hints():
    from tests.test_assessment_engine import blueprint

    model = provider_model(EvidenceBlueprint)
    schema = model.model_json_schema()
    assert "$defs" not in schema
    assert "properties" in schema["properties"]["planned_questions"]["items"]
    data = blueprint(1)
    for concept in data["concepts"]:
        concept.pop("evidence")
        concept["evidence_id"] = 99
    for plan in data["planned_questions"]:
        plan.pop("evidence_ids")
    with pytest.raises(ValidationError) as invalid:
        model.model_validate(data, context={"source": SOURCE, "passages": [SOURCE], "count": 1})
    assert validation_hints(invalid.value)[0]["rule"] == (
        "Use an evidence passage ID supplied by the application"
    )


def test_compaction_preserves_a_real_field_named_title():
    from pydantic import BaseModel

    class Child(BaseModel):
        title: str

    class Parent(BaseModel):
        child: Child

    model = provider_model(Parent)
    schema = model.model_json_schema()
    assert schema["properties"]["child"]["properties"]["title"]["type"] == "string"
    assert model.model_validate({"child": {"title": "Kept"}}).child.title == "Kept"


def test_sentence_evidence_keeps_conditions_separate_and_exact():
    source = "A high rate may overshoot. A low rate can be slow. Neither guarantees convergence."
    assert source_passages(source) == [
        "A high rate may overshoot.",
        "A low rate can be slow.",
        "Neither guarantees convergence.",
    ]


def test_explicit_scope_is_added_before_review_without_losing_stem_conditions():
    stem = "A learner uses a low rate. What does this imply about training time?"
    scoped = scope_question(stem)
    assert scoped == "Choose the answer supported by the notes. " + stem
    assert source_support_task(scoped)
    assert scope_question(scoped) == scoped
    long_stem = "a" * 500
    assert scope_question(long_stem) == long_stem
    assert not similar(scope_question("What is loss?"), scope_question("What is a step?"))


@pytest.mark.parametrize("kind", ["options", "feedback"])
def test_review_sentence_references_hydrate_exact_quotes_and_reject_unknown_ids(kind):
    payload = review_payload() if kind == "options" else feedback_review_payload()
    model = ReferencedQuizReview if kind == "options" else ReferencedFeedbackReview
    data = payload.model_dump()
    review = data["reviews"][0]
    for check in review.get("option_checks", [review]):
        check.pop("evidence_quote")
        check["evidence_id"] = 1
    context = {"source": SOURCE, "passages": [SOURCE]}
    result = model.model_validate(data, context=context)
    checks = getattr(result.reviews[0], "option_checks", [result.reviews[0]])
    assert all(check.evidence_quote == SOURCE for check in checks)
    review.get("option_checks", [review])[0]["evidence_id"] = 2
    with pytest.raises(ValidationError, match="passage ID"):
        model.model_validate(data, context=context)


async def test_negative_feedback_without_repair_text_still_rejects_question():
    feedback = feedback_review_payload()
    feedback.reviews[0].claims_supported = False
    llm = LLMService(Settings(_env_file=None, groq_api_key="test-only"))
    llm._create = AsyncMock(side_effect=[review_payload(), feedback])
    with patch("app.services.quiz_quality.secrets.SystemRandom") as random:
        random.return_value.shuffle.side_effect = lambda values: None
        problems = await _audit(llm, SOURCE, None, "medium", draft_payload().questions, [])
    assert "source support" in problems[0]


@pytest.mark.parametrize("failure", ["no_evidence", "missing_assumption"])
async def test_inconsistent_positive_review_is_rejected_without_reasking_whole_batch(failure):
    review = review_payload()
    check = review.reviews[0].option_checks[1]
    if failure == "no_evidence":
        check.evidence_quote = None
    else:
        check.missing_assumptions = ["An unstated condition is required."]
    llm = LLMService(Settings(_env_file=None, groq_api_key="test-only"))
    llm._create = AsyncMock(return_value=review)
    with patch("app.services.quiz_quality.secrets.SystemRandom") as random:
        random.return_value.shuffle.side_effect = lambda values: None
        problems = await _audit(llm, SOURCE, None, "medium", draft_payload().questions, [])
    assert "source_entailment" in problems[0]
    assert llm._create.await_count == 1


async def test_medium_quiz_recall_warmup_has_an_honest_easy_target():
    assert planned_difficulty("medium", "remember") == "easy"
    assert planned_difficulty("medium", "understand") == "medium"
    assert planned_difficulty("hard", "analyze") == "hard"
    question = draft_payload().questions[0]
    question.cognitive_level = "remember"
    question.difficulty = "easy"
    review = review_payload()
    review.reviews[0].actual_cognitive_level = "remember"
    review.reviews[0].actual_difficulty = "easy"
    llm = LLMService(Settings(_env_file=None, groq_api_key="test-only"))
    llm._create = AsyncMock(side_effect=[review, feedback_review_payload()])
    with patch("app.services.quiz_quality.secrets.SystemRandom") as random:
        random.return_value.shuffle.side_effect = lambda values: None
        problems = await _audit(llm, SOURCE, None, "medium", [question], [])
    assert not problems


@pytest.mark.parametrize("failure", ["issues", "no_key", "multiple_keys"])
async def test_negative_blind_review_without_repair_is_rejected_semantically(failure):
    question = draft_payload().questions[0]
    review = review_payload().model_dump()
    result = review["reviews"][0]
    result["repair"] = None
    if failure == "issues":
        result["issues"] = ["ambiguity"]
    elif failure == "no_key":
        result["defensible_option_ids"] = []
    else:
        result["defensible_option_ids"] = ["A", "B"]
    parsed = ReferencedQuizReview.model_validate(review, context={"source": SOURCE})
    llm = LLMService(Settings(_env_file=None, groq_api_key="test-only"))
    llm._create = AsyncMock(return_value=parsed)
    with patch("app.services.quiz_quality.secrets.SystemRandom") as random:
        random.return_value.shuffle.side_effect = lambda values: None
        problems = await _audit(llm, SOURCE, None, "medium", [question], [])
    assert 0 in problems
    assert llm._create.await_count == 1


def test_blind_review_schema_requests_task_evidence_before_classification():
    model = provider_model(ReferencedQuizReview)
    properties = list(model.model_json_schema()["properties"]["reviews"]["items"]["properties"])
    assert properties.index("justification") < properties.index("actual_cognitive_level")
    assert properties.index("justification") < properties.index("actual_difficulty")
