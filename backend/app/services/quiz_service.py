import secrets
from uuid import uuid4

from app.schemas.quiz import QuizOption, QuizResponse, QuizSchema
from app.storage.quiz_store import QuizStore


def create_public_quiz(quiz: QuizSchema, store: QuizStore) -> QuizResponse:
    correct = QuizOption(id=uuid4(), text=quiz.correct_answer)
    options = [correct, *(QuizOption(id=uuid4(), text=text) for text in quiz.distractors)]
    secrets.SystemRandom().shuffle(options)
    quiz_id = uuid4()
    store.add(quiz_id, correct.id, frozenset(option.id for option in options))
    return QuizResponse(quiz_id=quiz_id, question=quiz.question, options=options)
