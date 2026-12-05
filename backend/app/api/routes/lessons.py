from uuid import UUID

from fastapi import APIRouter, Request

from app.schemas.lesson import GenerateLessonQuizRequest, GenerateLessonRequest, LessonResponse
from app.schemas.quiz import QuizSetResponse

router = APIRouter(prefix="/lessons", tags=["lessons"])


@router.post("/generate", response_model=LessonResponse)
async def generate(payload: GenerateLessonRequest, request: Request) -> LessonResponse:
    return await request.app.state.lesson_service.generate(payload)


@router.post("/{lesson_id}/quiz", response_model=QuizSetResponse, response_model_exclude_none=True)
async def lesson_quiz(
    lesson_id: UUID, payload: GenerateLessonQuizRequest, request: Request
) -> QuizSetResponse:
    return await request.app.state.lesson_service.generate_quiz(
        lesson_id, payload.question_count, payload.difficulty
    )
