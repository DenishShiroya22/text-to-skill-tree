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


def provider_json(payload):
    if isinstance(payload, QuizDraftBatch):
        return json.dumps(
            {
                "questions": [
                    {
                        "concept_id": 1,
                        "evidence_ids": [1],
                        **item.model_dump(
                            exclude={"concept", "learning_objective", "evidence", "difficulty"},
                        ),
                    }
                    for item in payload.questions
                ],
            }
        )
    return payload.model_dump_json()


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
                question=f"Which direction should the update follow to reduce loss? ({index})",
                concept=CONCEPT,
                learning_objective=OBJECTIVE,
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
                    },
                    {
                        "id": "D",
                        "text": "Ignore the gradient.",
                        "rationale": "The method uses the gradient to determine the direction.",
                    },
                ],
            )
            for index in range(1, count + 1)
        ]
    )


def feedback_review_payload(count=1, repair=None):
    return FeedbackReviewSchema(
        reviews=[{"question_number": i, "repair": repair} for i in range(1, count + 1)]
    )


def review_payload(count=1):
    return QuizReviewSchema(
        reviews=[
            {"question_number": index, "defensible_option_ids": ["B"], "issues": []}
            for index in range(1, count + 1)
        ]
    )
