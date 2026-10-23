import secrets
from uuid import uuid4

from app.schemas.quiz import QuizBatchSchema, QuizOption, QuizResponse, QuizSchema, QuizSetResponse
from app.storage.quiz_store import QuizStore


def _prepare_question(quiz: QuizSchema) -> tuple[QuizResponse, QuizOption]:
    correct = QuizOption(id=uuid4(), text=quiz.correct_answer)
    options = [correct, *(QuizOption(id=uuid4(), text=text) for text in quiz.distractors)]
    secrets.SystemRandom().shuffle(options)
    quiz_id = uuid4()
    return QuizResponse(quiz_id=quiz_id, question=quiz.question, options=options), correct


def create_public_quiz(quiz: QuizSchema, store: QuizStore) -> QuizResponse:
    question, correct = _prepare_question(quiz)
    store.add(question.quiz_id, correct.id, frozenset(option.id for option in question.options))
    return question


def create_public_quizzes(batch: QuizBatchSchema, store: QuizStore) -> QuizSetResponse:
    prepared = [_prepare_question(quiz) for quiz in batch.questions]
    store.add_many(
        [
            (question.quiz_id, correct.id, frozenset(option.id for option in question.options))
            for question, correct in prepared
        ]
    )
    return QuizSetResponse(questions=[question for question, _ in prepared])
