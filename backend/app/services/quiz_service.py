import secrets
from uuid import uuid4

from app.schemas.quiz import QuizBatchSchema, QuizOption, QuizResponse, QuizSchema, QuizSetResponse
from app.schemas.quiz_quality import QuizDraft, QuizDraftBatch
from app.storage.quiz_store import QuizFeedback, QuizStore


def _prepare_question(quiz: QuizSchema) -> tuple[QuizResponse, QuizOption]:
    correct = QuizOption(id=uuid4(), text=quiz.correct_answer)
    options = [correct, *(QuizOption(id=uuid4(), text=text) for text in quiz.distractors)]
    secrets.SystemRandom().shuffle(options)
    quiz_id = uuid4()
    return QuizResponse(quiz_id=quiz_id, question=quiz.question, options=options), correct


def _publish(questions: list[QuizSchema] | list[QuizDraft], store: QuizStore) -> list[QuizResponse]:
    public = []
    entries = []
    feedback = {}
    for quiz in questions:
        if isinstance(quiz, QuizDraft):
            mapped = {
                option.id: QuizOption(id=uuid4(), text=option.text) for option in quiz.options
            }
            correct = mapped[quiz.correct_option_id]
            options = list(mapped.values())
            secrets.SystemRandom().shuffle(options)
            question = QuizResponse(
                quiz_id=uuid4(), question=quiz.question, options=options, difficulty=quiz.difficulty
            )
            feedback[question.quiz_id] = QuizFeedback(
                quiz.explanation,
                quiz.takeaway,
                {mapped[option.id].id: option.rationale for option in quiz.options},
            )
        else:
            question, correct = _prepare_question(quiz)
        public.append(question)
        entries.append((question.quiz_id, correct.id, frozenset(o.id for o in question.options)))
    store.add_many(entries, feedback=feedback)
    return public


def create_public_quiz(quiz: QuizSchema | QuizDraft, store: QuizStore) -> QuizResponse:
    return _publish([quiz] if isinstance(quiz, QuizDraft) else [quiz], store)[0]


def create_public_quizzes(
    batch: QuizBatchSchema | QuizDraftBatch, store: QuizStore
) -> QuizSetResponse:
    return QuizSetResponse(questions=_publish(batch.questions, store))
