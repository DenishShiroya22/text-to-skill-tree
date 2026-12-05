from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app
from app.schemas.quiz import QuizBatchSchema, QuizSchema
from app.storage.quiz_store import QuizStore

SOURCE = "Gradient descent minimizes a loss function by following the negative gradient."


@pytest.fixture
def sample_quiz():
    return QuizSchema(
        question="What does gradient descent minimize?",
        correct_answer="A loss function",
        distractors=["A network address", "A file size", "A sorting key"],
    )


@pytest.fixture
def sample_batch(sample_quiz):
    return QuizBatchSchema(
        questions=[
            sample_quiz.model_copy(update={"question": f"{sample_quiz.question} ({index + 1})"})
            for index in range(5)
        ]
    )


@pytest.fixture
def clock():
    return [datetime(2026, 1, 1, tzinfo=UTC)]


@pytest.fixture
def app(sample_quiz, clock):
    app = create_app(Settings(_env_file=None, groq_api_key=""))
    app.state.llm_service.generate = AsyncMock(
        side_effect=lambda text, question_count, difficulty: QuizBatchSchema(
            questions=[
                sample_quiz.model_copy(
                    update={"question": f"Question {index + 1}: {sample_quiz.question}"}
                )
                for index in range(question_count)
            ]
        )
    )
    app.state.quiz_store = QuizStore(ttl_seconds=60, clock=lambda: clock[0])
    return app


@pytest.fixture
async def client(app):
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
    ) as client:
        yield client


@pytest.fixture
async def generated(client):
    response = await client.post("/api/quiz/generate", json={"text": SOURCE})
    assert response.status_code == 200
    return response.json()["questions"][0]
