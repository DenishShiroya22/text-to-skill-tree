from fastapi import APIRouter, Request

from app.schemas.quiz import (
    GenerateQuizRequest,
    QuizResponse,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
)
from app.services.quiz_service import create_public_quiz

router = APIRouter(prefix="/quiz", tags=["quiz"])


@router.post("/generate", response_model=QuizResponse)
async def generate(payload: GenerateQuizRequest, request: Request) -> QuizResponse:
    quiz = await request.app.state.llm_service.generate(payload.text)
    return create_public_quiz(quiz, request.app.state.quiz_store)


@router.post("/submit", response_model=SubmitAnswerResponse)
async def submit(payload: SubmitAnswerRequest, request: Request) -> SubmitAnswerResponse:
    return request.app.state.quiz_store.submit(payload.quiz_id, payload.selected_option_id)
