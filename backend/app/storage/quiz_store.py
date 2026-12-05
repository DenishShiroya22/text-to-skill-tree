from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock
from uuid import UUID, uuid4

from app.errors import AppError
from app.personas import PersonaId
from app.schemas.assessment import AssessmentSummary, PerformanceGroup
from app.schemas.quiz import SubmitAnswerResponse
from app.schemas.quiz_quality import ContentAnalysisSchema, QuizDraft


@dataclass
class QuizFeedback:
    explanation: str
    takeaway: str
    rationales: dict[UUID, str]
    concept: str | None = None
    cognitive_level: str | None = None
    category: str | None = None
    misconceptions: dict[UUID, str] | None = None
    option_texts: dict[UUID, str] | None = None


@dataclass(frozen=True)
class AssessmentContext:
    source: str
    lesson: str | None = None
    persona: PersonaId | None = None
    analysis: ContentAnalysisSchema | None = None


@dataclass(frozen=True)
class StoredAssessment:
    assessment_id: UUID
    question_ids: tuple[UUID, ...]
    drafts: tuple[QuizDraft, ...]
    context: AssessmentContext | None
    expires_at: datetime


@dataclass
class StoredQuiz:
    correct_option_id: UUID
    option_ids: frozenset[UUID]
    created_at: datetime
    expires_at: datetime
    selected_option_id: UUID | None = None
    feedback: QuizFeedback | None = None


class QuizStore:
    def __init__(
        self,
        ttl_seconds: int = 1800,
        capacity: int = 1000,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self._ttl = timedelta(seconds=ttl_seconds)
        self._capacity = capacity
        self._clock = clock
        self._quizzes: dict[UUID, StoredQuiz] = {}
        self._assessments: dict[UUID, StoredAssessment] = {}
        self._lock = Lock()

    def add(self, quiz_id: UUID, correct_option_id: UUID, option_ids: frozenset[UUID]) -> None:
        self.add_many([(quiz_id, correct_option_id, option_ids)])

    def add_many(
        self,
        entries: list[tuple[UUID, UUID, frozenset[UUID]]],
        *,
        feedback: dict[UUID, QuizFeedback] | None = None,
        drafts: list[QuizDraft] | None = None,
        context: AssessmentContext | None = None,
    ) -> UUID | None:
        with self._lock:
            now = self._clock()
            self._quizzes = {
                key: value for key, value in self._quizzes.items() if value.expires_at > now
            }
            self._assessments = {
                key: value for key, value in self._assessments.items() if value.expires_at > now
            }
            if len(self._quizzes) + len(entries) > self._capacity:
                raise AppError(
                    503, "quiz_capacity", "Quiz storage is busy. Please try again later."
                )
            for quiz_id, correct_option_id, option_ids in entries:
                self._quizzes[quiz_id] = StoredQuiz(
                    correct_option_id,
                    option_ids,
                    now,
                    now + self._ttl,
                    feedback=feedback.get(quiz_id) if feedback else None,
                )
            if drafts:
                assessment_id = uuid4()
                self._assessments[assessment_id] = StoredAssessment(
                    assessment_id,
                    tuple(entry[0] for entry in entries),
                    tuple(drafts),
                    context,
                    now + self._ttl,
                )
                return assessment_id
            return None

    def _assessment(self, assessment_id: UUID) -> StoredAssessment:
        assessment = self._assessments.get(assessment_id)
        if assessment is None:
            raise AppError(404, "assessment_not_found", "Assessment not found. Start a new quiz.")
        if assessment.expires_at <= self._clock():
            raise AppError(
                410, "assessment_expired", "This assessment has expired. Start a new quiz."
            )
        return assessment

    def summary(self, assessment_id: UUID) -> AssessmentSummary:
        with self._lock:
            assessment = self._assessment(assessment_id)
            quizzes = [self._quizzes[key] for key in assessment.question_ids]
            if any(quiz.selected_option_id is None for quiz in quizzes):
                raise AppError(
                    409, "assessment_incomplete", "Finish the quiz before viewing its review."
                )

            def group(name, items):
                answered = sum(item.selected_option_id is not None for item in items)
                correct = sum(item.selected_option_id == item.correct_option_id for item in items)
                incorrect = answered - correct
                label = (
                    "Needs additional practice"
                    if incorrect
                    else (
                        "Demonstrated understanding"
                        if answered >= 2
                        else "Insufficient assessment evidence"
                    )
                )
                return PerformanceGroup(
                    name=name,
                    total=len(items),
                    answered=answered,
                    correct=correct,
                    incorrect=incorrect,
                    percentage=round(100 * correct / len(items), 1),
                    evidence=label,
                )

            def groups(attribute):
                grouped = {}
                for quiz in quizzes:
                    name = getattr(quiz.feedback, attribute, None) or "Unclassified"
                    grouped.setdefault(name, []).append(quiz)
                return [group(name, items) for name, items in grouped.items()]

            total = group("Assessment", quizzes)
            concepts = groups("concept")
            misconceptions = []
            review_notes = {}
            for quiz in quizzes:
                if quiz.feedback and quiz.selected_option_id != quiz.correct_option_id:
                    misconception = (quiz.feedback.misconceptions or {}).get(
                        quiz.selected_option_id
                    )
                    if misconception and misconception not in misconceptions:
                        misconceptions.append(misconception)
                    if quiz.selected_option_id is not None and quiz.feedback.concept:
                        review_notes.setdefault(quiz.feedback.concept, quiz.feedback.explanation)
            return AssessmentSummary(
                assessment_id=assessment_id,
                total=total.total,
                answered=total.answered,
                correct=total.correct,
                incorrect=total.incorrect,
                percentage=total.percentage,
                complete=total.answered == total.total,
                by_concept=concepts,
                by_cognitive_level=groups("cognitive_level"),
                by_category=groups("category"),
                misconceptions=misconceptions,
                suggested_topics=[item.name for item in concepts if item.incorrect],
                review_notes=[
                    f"{concept}: {explanation}" for concept, explanation in review_notes.items()
                ],
            )

    def practice_context(self, assessment_id: UUID) -> tuple[StoredAssessment, list[str]]:
        with self._lock:
            assessment = self._assessment(assessment_id)
            topics = []
            for key in assessment.question_ids:
                quiz = self._quizzes[key]
                if quiz.selected_option_id is None:
                    raise AppError(
                        409, "assessment_incomplete", "Finish the quiz before targeted practice."
                    )
                if quiz.selected_option_id != quiz.correct_option_id and quiz.feedback:
                    if quiz.feedback.concept and quiz.feedback.concept not in topics:
                        topics.append(quiz.feedback.concept)
            if not topics or not assessment.context:
                raise AppError(
                    422, "no_weak_concepts", "No weak concepts are available for targeted practice."
                )
            return assessment, topics

    def submit(self, quiz_id: UUID, selected_option_id: UUID) -> SubmitAnswerResponse:
        with self._lock:
            quiz = self._quizzes.get(quiz_id)
            if quiz is None:
                raise AppError(404, "quiz_not_found", "Quiz not found. Generate a new question.")
            if quiz.expires_at <= self._clock():
                raise AppError(
                    410, "quiz_expired", "This quiz has expired. Generate a new question."
                )
            if selected_option_id not in quiz.option_ids:
                raise AppError(422, "invalid_option", "Choose an option belonging to this quiz.")
            if (
                quiz.selected_option_id is not None
                and quiz.selected_option_id != selected_option_id
            ):
                raise AppError(409, "already_graded", "This quiz has already been graded.")
            quiz.selected_option_id = selected_option_id
            correct = selected_option_id == quiz.correct_option_id
            feedback = quiz.feedback
            return SubmitAnswerResponse(
                is_correct=correct,
                correct_option_id=quiz.correct_option_id,
                message="Excellent! Your answer is correct."
                if correct
                else "Not quite. Review the highlighted answer and try another question.",
                explanation=feedback.explanation if feedback else None,
                selected_option_rationale=feedback.rationales[selected_option_id]
                if feedback and not correct
                else None,
                takeaway=feedback.takeaway if feedback and not correct else None,
                concept=feedback.concept if feedback else None,
                cognitive_level=feedback.cognitive_level if feedback else None,
                category=feedback.category if feedback else None,
                misconception=(feedback.misconceptions or {}).get(selected_option_id)
                if feedback and not correct
                else None,
                selected_answer=(feedback.option_texts or {}).get(selected_option_id)
                if feedback
                else None,
                correct_answer=(feedback.option_texts or {}).get(quiz.correct_option_id)
                if feedback
                else None,
            )
