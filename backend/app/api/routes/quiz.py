from fastapi import APIRouter, Request

from app.schemas.quiz import (
    GenerateQuizRequest,
    GenerateSingleQuizRequest,
    QuizResponse,
    QuizSetResponse,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
)
from app.services.quiz_service import create_public_quiz, create_public_quizzes

router = APIRouter(prefix="/quiz", tags=["quiz"])


@router.post("/generate", response_model=QuizSetResponse, response_model_exclude_none=True)
async def generate(payload: GenerateQuizRequest, request: Request) -> QuizSetResponse:
    quiz = await request.app.state.llm_service.generate(
        payload.text, payload.question_count, payload.difficulty
    )
    return create_public_quizzes(quiz, request.app.state.quiz_store)


@router.post("/generate/single", response_model=QuizResponse, response_model_exclude_none=True)
async def generate_single(payload: GenerateSingleQuizRequest, request: Request) -> QuizResponse:
    batch = await request.app.state.llm_service.generate(payload.text, 1, payload.difficulty)
    return create_public_quiz(batch.questions[0], request.app.state.quiz_store)


@router.post("/submit", response_model=SubmitAnswerResponse, response_model_exclude_none=True)
async def submit(payload: SubmitAnswerRequest, request: Request) -> SubmitAnswerResponse:
    return request.app.state.quiz_store.submit(payload.quiz_id, payload.selected_option_id)
