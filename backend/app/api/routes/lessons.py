from uuid import UUID

from fastapi import APIRouter, Request

from app.schemas.lesson import GenerateLessonRequest, LessonResponse
from app.schemas.quiz import QuizResponse

router = APIRouter(prefix="/lessons", tags=["lessons"])


@router.post("/generate", response_model=LessonResponse)
async def generate(payload: GenerateLessonRequest, request: Request) -> LessonResponse:
    return await request.app.state.lesson_service.generate(payload)


@router.post("/{lesson_id}/quiz", response_model=QuizResponse)
async def lesson_quiz(lesson_id: UUID, request: Request) -> QuizResponse:
    return await request.app.state.lesson_service.generate_quiz(lesson_id)
