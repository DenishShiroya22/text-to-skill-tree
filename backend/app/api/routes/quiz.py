from uuid import UUID

from fastapi import APIRouter, Request

from app.schemas.assessment import AssessmentSummary, PracticeRequest
from app.schemas.quiz import (
    GenerateQuizRequest,
    GenerateSingleQuizRequest,
    QuizResponse,
    QuizSetResponse,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
)
from app.services.quiz_quality import generate_verified_quiz
from app.services.quiz_service import create_public_quiz, create_public_quizzes
from app.storage.quiz_store import AssessmentContext

router = APIRouter(prefix="/quiz", tags=["quiz"])


@router.post("/generate", response_model=QuizSetResponse, response_model_exclude_none=True)
async def generate(payload: GenerateQuizRequest, request: Request) -> QuizSetResponse:
    quiz = await request.app.state.llm_service.generate(
        payload.text, payload.question_count, payload.difficulty
    )
    return create_public_quizzes(
        quiz,
        request.app.state.quiz_store,
        AssessmentContext(payload.text, analysis=getattr(quiz, "analysis", None)),
    )


@router.post("/generate/single", response_model=QuizResponse, response_model_exclude_none=True)
async def generate_single(payload: GenerateSingleQuizRequest, request: Request) -> QuizResponse:
    batch = await request.app.state.llm_service.generate(payload.text, 1, payload.difficulty)
    return create_public_quiz(
        batch.questions[0],
        request.app.state.quiz_store,
        AssessmentContext(payload.text, analysis=getattr(batch, "analysis", None)),
    )


@router.get("/assessments/{assessment_id}", response_model=AssessmentSummary)
async def assessment_summary(assessment_id: UUID, request: Request) -> AssessmentSummary:
    return request.app.state.quiz_store.summary(assessment_id)


@router.post(
    "/assessments/{assessment_id}/practice",
    response_model=QuizSetResponse,
    response_model_exclude_none=True,
)
async def practice(
    assessment_id: UUID, payload: PracticeRequest, request: Request
) -> QuizSetResponse:
    store = request.app.state.quiz_store
    original, topics = store.practice_context(assessment_id)
    context = original.context
    batch = await generate_verified_quiz(
        request.app.state.llm_service,
        context.source,
        payload.question_count,
        payload.difficulty,
        lesson=context.lesson,
        persona=context.persona,
        focus=topics,
        avoid=list(original.drafts),
        cached_analysis=context.analysis,
    )
    store.practice_context(assessment_id)
    return create_public_quizzes(
        batch,
        store,
        AssessmentContext(
            context.source,
            context.lesson,
            context.persona,
            batch.analysis,
        ),
    )


@router.post("/submit", response_model=SubmitAnswerResponse, response_model_exclude_none=True)
async def submit(payload: SubmitAnswerRequest, request: Request) -> SubmitAnswerResponse:
    return request.app.state.quiz_store.submit(payload.quiz_id, payload.selected_option_id)
