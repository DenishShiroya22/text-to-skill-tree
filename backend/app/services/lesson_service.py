import re
from uuid import UUID

from app.errors import AppError
from app.schemas.lesson import GenerateLessonRequest, LessonResponse
from app.schemas.quiz import Difficulty, QuizSetResponse
from app.services.llm_service import LLMService
from app.services.quiz_service import create_public_quizzes
from app.storage.lesson_store import LessonStore
from app.storage.quiz_store import AssessmentContext, QuizStore


class LessonService:
    def __init__(self, llm: LLMService, lessons: LessonStore, quizzes: QuizStore):
        self.llm = llm
        self.lessons = lessons
        self.quizzes = quizzes

    async def generate(self, payload: GenerateLessonRequest) -> LessonResponse:
        words = re.findall(r"[^\W\d_]+", payload.text.casefold())
        if not words or len(set("".join(words))) < 4:
            raise AppError(
                422, "insufficient_source", "Add meaningful educational facts or definitions."
            )
        lesson = await self.llm.generate_lesson(payload.text, payload.persona)
        if not lesson.source_sufficient:
            raise AppError(
                422,
                "insufficient_source",
                "Add more educational facts or definitions so your tutor can teach them.",
            )
        stored = self.lessons.add(payload.text, payload.persona, lesson)
        return LessonResponse(
            lesson_id=stored.lesson_id,
            persona=stored.persona,
            **lesson.model_dump(exclude={"source_sufficient"}),
        )

    async def generate_quiz(
        self, lesson_id: UUID, question_count: int = 5, difficulty: Difficulty = "medium"
    ) -> QuizSetResponse:
        stored = self.lessons.get(lesson_id)
        batch = await self.llm.generate_lesson_quiz(
            stored.source_text,
            stored.persona,
            question_count,
            lesson=stored.lesson.as_quiz_source(),
            difficulty=difficulty,
        )
        # A lesson that expired during inference must not produce a new active quiz.
        self.lessons.get(lesson_id)
        return create_public_quizzes(
            batch,
            self.quizzes,
            AssessmentContext(
                stored.source_text,
                stored.lesson.as_quiz_source(),
                stored.persona,
                getattr(batch, "analysis", None),
            ),
        )
