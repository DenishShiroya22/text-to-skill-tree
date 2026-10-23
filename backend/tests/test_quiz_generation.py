from unittest.mock import patch
from uuid import UUID

import pytest

from app.services.quiz_service import create_public_quiz
from app.storage.quiz_store import QuizStore
from tests.conftest import SOURCE


async def test_generate_public_response(client, app):
    response = await client.post("/api/quiz/generate", json={"text": f"  {SOURCE}\n"})
    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"quiz_id", "question", "options"}
    assert len(data["options"]) == 4
    assert len({option["id"] for option in data["options"]}) == 4
    UUID(data["quiz_id"])
    for option in data["options"]:
        UUID(option["id"])
        assert set(option) == {"id", "text"}
    assert "correct_answer" not in response.text
    assert "correct_option_id" not in response.text
    app.state.llm_service.generate.assert_awaited_once_with(SOURCE)


@pytest.mark.parametrize("text", ["", "  \n\t", "x" * 19, "x" * 12001])
async def test_invalid_input(client, app, text):
    response = await client.post("/api/quiz/generate", json={"text": text})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    app.state.llm_service.generate.assert_not_called()


@pytest.mark.parametrize(
    "body", [{}, {"text": 42}, {"url": "https://test.com"}, {"text": SOURCE, "extra": 1}]
)
async def test_wrong_request_shape(client, body):
    assert (await client.post("/api/quiz/generate", json=body)).status_code == 422


@pytest.mark.parametrize("text", ["x" * 20, "x" * 12000, "# Heading\n\n" + SOURCE])
async def test_boundaries_and_markdown(client, text):
    assert (await client.post("/api/quiz/generate", json={"text": text})).status_code == 200


def test_shuffle_preserves_correct_id(sample_quiz):
    store = QuizStore()
    with patch("app.services.quiz_service.secrets.SystemRandom") as random:
        random.return_value.shuffle.side_effect = lambda options: options.reverse()
        quiz = create_public_quiz(sample_quiz, store)
    random.return_value.shuffle.assert_called_once()
    assert quiz.options[-1].text == sample_quiz.correct_answer
    assert store.submit(quiz.quiz_id, quiz.options[-1].id).is_correct


def test_new_generations_use_new_ids(sample_quiz):
    store = QuizStore()
    first, second = [create_public_quiz(sample_quiz, store) for _ in range(2)]
    assert first.quiz_id != second.quiz_id
    assert not {o.id for o in first.options} & {o.id for o in second.options}
