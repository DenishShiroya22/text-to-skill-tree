import json

from app.schemas.quiz_quality import (
    ContentAnalysisSchema,
    FeedbackReviewSchema,
    QuizDraft,
    QuizDraftBatch,
    QuizReviewSchema,
)
from tests.conftest import SOURCE

CONCEPT = "Gradient descent"
OBJECTIVE = "Explain why the update follows the negative gradient"
EXPLANATION = "Gradient descent uses the negative gradient to minimize the loss."


STEMS = [
    "Which direction should the update follow to reduce loss? (1)",
    "How would a smaller step change the next update?",
    "Why can a parameter search fail to settle?",
    "Which conclusion about global optimality is justified?",
    "How does changing the objective affect the optimization task?",
    "Which observation suggests unstable training rather than slow progress?",
    "What distinguishes the loss value from its local slope?",
    "How can an iteration budget differ from a step-size setting?",
    "What evidence would support a better prediction after training?",
    "Which calculation determines a descent direction at a fixed point?",
    "When does a local solution remain globally uncertain?",
    "How should two converged runs with different losses be compared?",
    "Why is parameter initialization relevant to the resulting solution?",
    "Which intervention changes update magnitude without changing its sign?",
    "What assumption is required before predicting the next loss?",
    "How can repeated overshooting be diagnosed from a trace?",
    "Which relationship links errors to the optimization objective?",
    "What information is missing from a single final parameter vector?",
    "Which explanation separates convergence from prediction quality?",
    "How would a changed gradient influence the same update rule?",
]


def provider_json(payload, body=None):
    request = {}
    if body:
        try:
            request = json.loads(body["messages"][1]["content"])
        except (ValueError, TypeError):
            pass
    if isinstance(payload, ContentAnalysisSchema):
        count = request.get("question_count", 1)
        data = payload.model_dump()
        data.update(
            supported_question_count=20,
            adaptation_reason="Test fixture uses understanding tasks.",
            planned_questions=[
                {
                    "plan_id": i + 1,
                    "concept_id": 1,
                    "learning_objective": STEMS[i],
                    "question_type": "conceptual",
                    "cognitive_level": "understand",
                    "evidence_ids": [1],
                    "expected_reasoning": "Use the direction stated in the source.",
                    "misconceptions": ["Confusing ascent with descent"],
                }
                for i in range(count)
            ],
        )
        tool_name = body.get("tools", [{}])[0].get("function", {}).get("name") if body else None
        if tool_name == "EvidenceBlueprint" or isinstance(request.get("original_notes"), list):
            passages = request["original_notes"]
            for concept in data["concepts"]:
                quote = concept.pop("evidence")
                concept["evidence_id"] = next(
                    (item["id"] for item in passages if item["text"] == quote), len(passages) + 1
                )
            for plan in data["planned_questions"]:
                plan.pop("evidence_ids")
        return json.dumps(data)
    if isinstance(payload, QuizDraftBatch):
        plans = request.get("plans") or [{"plan_id": i + 1} for i in range(len(payload.questions))]
        encoded = json.dumps(
            {
                "questions": [
                    {
                        "plan_id": plan["plan_id"],
                        "concept_id": 1,
                        "evidence_ids": [1],
                        **item.model_dump(
                            exclude={
                                "concept",
                                "learning_objective",
                                "evidence",
                                "difficulty",
                                "cognitive_level",
                                "inference",
                                "plan_id",
                            }
                        ),
                    }
                    for plan, item in zip(plans, payload.questions, strict=True)
                ]
            }
        )
        if request.get("plans"):
            values = json.loads(encoded)
            for item in values["questions"]:
                for key in ("concept_id", "evidence_ids", "question_type"):
                    item.pop(key)
            return json.dumps(values)
        return encoded
    data = payload.model_dump()
    if isinstance(payload, QuizReviewSchema) and request:
        for item, question in zip(data["reviews"], request["questions"], strict=True):
            original_texts = {
                "A": "Follow the positive gradient.",
                "B": "Follow the negative gradient.",
                "C": "Move perpendicular to the gradient.",
                "D": "Ignore the gradient.",
            }
            item["defensible_option_ids"] = [
                next(
                    option["id"]
                    for option in question["options"]
                    if option["text"] == original_texts[key]
                )
                for key in item["defensible_option_ids"]
            ]
            mapping = {
                old: next(option["id"] for option in question["options"] if option["text"] == text)
                for old, text in original_texts.items()
            }
            for check in item["option_checks"]:
                check["id"] = mapping[check["id"]]
    if isinstance(payload, (QuizReviewSchema, FeedbackReviewSchema)) and isinstance(
        request.get("original_notes"), list
    ):
        passages = request["original_notes"]
        for review in data["reviews"]:
            for check in review.get("option_checks", [review]):
                quote = check.pop("evidence_quote")
                check["evidence_id"] = (
                    next(
                        (item["id"] for item in passages if item["text"] == quote),
                        len(passages) + 1,
                    )
                    if quote
                    else None
                )
    return json.dumps(data)


def analysis_payload():
    return ContentAnalysisSchema(
        source_sufficient=True,
        main_topic=CONCEPT,
        summary=SOURCE,
        concepts=[{"name": CONCEPT, "objective": OBJECTIVE, "evidence": SOURCE}],
        definitions=[],
        relationships=["The update follows the negative gradient."],
        processes=[],
        misconceptions=["Following the positive gradient minimizes the loss."],
    )


def draft_payload(count=1, difficulty="medium"):
    return QuizDraftBatch(
        questions=[
            QuizDraft(
                question=STEMS[index - 1],
                concept=CONCEPT,
                learning_objective=STEMS[index - 1],
                question_type="conceptual",
                difficulty=difficulty,
                evidence=[SOURCE],
                correct_option_id="B",
                explanation=EXPLANATION,
                takeaway="Follow the negative gradient.",
                options=[
                    {
                        "id": "A",
                        "text": "Follow the positive gradient.",
                        "rationale": "This reverses the direction described in the notes.",
                        "misconception": "Reversing ascent and descent",
                        "selection_reason": "Confusing the gradient with the update direction",
                    },
                    {
                        "id": "B",
                        "text": "Follow the negative gradient.",
                        "rationale": "This is the update direction used to minimize the loss.",
                    },
                    {
                        "id": "C",
                        "text": "Move perpendicular to the gradient.",
                        "rationale": "This does not follow the negative gradient.",
                        "misconception": "Confusing perpendicular motion with descent",
                        "selection_reason": "Trying to avoid changing loss",
                    },
                    {
                        "id": "D",
                        "text": "Ignore the gradient.",
                        "rationale": "The method uses the gradient to determine the direction.",
                        "misconception": "Ignoring derivative information",
                        "selection_reason": "Assuming any adjustment reduces error",
                    },
                ],
            )
            for index in range(1, count + 1)
        ]
    )


def feedback_review_payload(count=1, repair=None):
    return FeedbackReviewSchema(
        reviews=[
            {
                "question_number": i,
                "repair": repair,
                "answer_supported": not bool(repair),
                "claims_supported": not bool(repair),
                "evidence_quote": SOURCE,
            }
            for i in range(1, count + 1)
        ]
    )


def review_payload(count=1, difficulty="medium"):
    return QuizReviewSchema(
        reviews=[
            {
                "question_number": index,
                "defensible_option_ids": ["B"],
                "issues": [],
                "actual_cognitive_level": "understand",
                "actual_difficulty": difficulty,
                "justification": "The question follows the supplied relationship.",
                "scores": {
                    "correctness": 5,
                    "grounding": 5,
                    "distractors": 5,
                    "cognitive_alignment": 5,
                    "difficulty_alignment": 5,
                    "clarity": 5,
                    "educational_value": 5,
                },
                "option_checks": [
                    {
                        "id": label,
                        "verdict": "entailed" if label == "B" else "contradicted",
                        "reason": "Use the source's stated direction.",
                        "evidence_quote": SOURCE,
                        "missing_assumptions": [],
                    }
                    for label in ("A", "B", "C", "D")
                ],
            }
            for index in range(1, count + 1)
        ]
    )
