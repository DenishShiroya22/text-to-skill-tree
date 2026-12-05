from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock
from uuid import UUID

from app.errors import AppError
from app.schemas.quiz import SubmitAnswerResponse


@dataclass
class QuizFeedback:
    explanation: str
    takeaway: str
    rationales: dict[UUID, str]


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
        self._lock = Lock()

    def add(self, quiz_id: UUID, correct_option_id: UUID, option_ids: frozenset[UUID]) -> None:
        self.add_many([(quiz_id, correct_option_id, option_ids)])

    def add_many(
        self,
        entries: list[tuple[UUID, UUID, frozenset[UUID]]],
        *,
        feedback: dict[UUID, QuizFeedback] | None = None,
    ) -> None:
        with self._lock:
            now = self._clock()
            self._quizzes = {
                key: value for key, value in self._quizzes.items() if value.expires_at > now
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
            )
