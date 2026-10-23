from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest

from app.errors import AppError
from app.services.quiz_service import create_public_quiz, create_public_quizzes
from app.storage.quiz_store import QuizStore


async def test_correct_answer(client, generated, app):
    option = next(o for o in generated["options"] if o["text"] == "A loss function")
    response = await client.post(
        "/api/quiz/submit",
        json={
            "quiz_id": generated["quiz_id"],
            "selected_option_id": option["id"],
        },
    )
    assert response.status_code == 200
    assert response.json()["is_correct"] is True
    assert response.json()["correct_option_id"] == option["id"]
    app.state.llm_service.generate.assert_awaited_once()


async def test_incorrect_answer_and_resubmission(client, generated):
    right = next(o for o in generated["options"] if o["text"] == "A loss function")
    wrong = next(o for o in generated["options"] if o["id"] != right["id"])
    payload = {"quiz_id": generated["quiz_id"], "selected_option_id": wrong["id"]}
    first = await client.post("/api/quiz/submit", json=payload)
    assert first.json()["is_correct"] is False
    assert first.json()["correct_option_id"] == right["id"]
    assert (await client.post("/api/quiz/submit", json=payload)).json() == first.json()
    payload["selected_option_id"] = right["id"]
    assert (await client.post("/api/quiz/submit", json=payload)).status_code == 409


async def test_unknown_quiz(client):
    response = await client.post(
        "/api/quiz/submit",
        json={
            "quiz_id": str(uuid4()),
            "selected_option_id": str(uuid4()),
        },
    )
    assert response.status_code == 404


@pytest.mark.parametrize("quiz_id,option_id", [("bad", str(uuid4())), (str(uuid4()), "bad")])
async def test_malformed_ids(client, quiz_id, option_id):
    assert (
        await client.post(
            "/api/quiz/submit",
            json={
                "quiz_id": quiz_id,
                "selected_option_id": option_id,
            },
        )
    ).status_code == 422


async def test_expiration(client, generated, clock):
    clock[0] += timedelta(seconds=60)
    response = await client.post(
        "/api/quiz/submit",
        json={
            "quiz_id": generated["quiz_id"],
            "selected_option_id": generated["options"][0]["id"],
        },
    )
    assert response.status_code == 410


async def test_unknown_option(client, generated):
    response = await client.post(
        "/api/quiz/submit",
        json={
            "quiz_id": generated["quiz_id"],
            "selected_option_id": str(uuid4()),
        },
    )
    assert response.status_code == 422
    assert "correct_option_id" not in response.text


def test_store_capacity_and_expired_cleanup(sample_quiz, clock):
    store = QuizStore(ttl_seconds=60, capacity=1, clock=lambda: clock[0])
    create_public_quiz(sample_quiz, store)
    with pytest.raises(AppError) as error:
        create_public_quiz(sample_quiz, store)
    assert error.value.status == 503
    clock[0] += timedelta(seconds=60)
    create_public_quiz(sample_quiz, store)


def test_concurrent_submissions_only_allow_first_answer(sample_quiz):
    store = QuizStore()
    quiz = create_public_quiz(sample_quiz, store)

    def submit(option):
        try:
            return store.submit(quiz.quiz_id, option.id)
        except AppError as error:
            assert error.status == 409
            return None

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(submit, quiz.options))
    assert sum(result is not None for result in results) == 1


def test_batch_storage_is_atomic_when_capacity_is_insufficient(sample_batch):
    store = QuizStore(capacity=4)
    with pytest.raises(AppError) as error:
        create_public_quizzes(sample_batch, store)
    assert error.value.status == 503
    assert store._quizzes == {}
