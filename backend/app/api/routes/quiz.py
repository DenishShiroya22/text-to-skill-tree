from fastapi import APIRouter, Request

from app.schemas.quiz import (
    GenerateQuizRequest,
    QuizSetResponse,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
)
from app.services.quiz_service import create_public_quizzes

router = APIRouter(prefix="/quiz", tags=["quiz"])


@router.post("/generate", response_model=QuizSetResponse)
async def generate(payload: GenerateQuizRequest, request: Request) -> QuizSetResponse:
    quiz = await request.app.state.llm_service.generate(payload.text, payload.question_count)
    return create_public_quizzes(quiz, request.app.state.quiz_store)


@router.post("/submit", response_model=SubmitAnswerResponse)
async def submit(payload: SubmitAnswerRequest, request: Request) -> SubmitAnswerResponse:
    return request.app.state.quiz_store.submit(payload.quiz_id, payload.selected_option_id)
