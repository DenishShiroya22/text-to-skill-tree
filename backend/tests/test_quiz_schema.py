import pytest
from pydantic import ValidationError

from app.schemas.quiz import GenerateQuizRequest, QuizSchema, quiz_batch_model


@pytest.mark.parametrize(
    "patch",
    [
        {"question": " "},
        {"correct_answer": "\n"},
        {"distractors": []},
        {"distractors": ["one", "two"]},
        {"distractors": ["1", "2", "3", "4"]},
        {"distractors": ["", "two", "three"]},
        {"distractors": ["a LOSS   function", "two", "three"]},
        {"distractors": ["one", " ONE ", "three"]},
        {"question": 15},
        {"extra": "not permitted"},
    ],
)
def test_invalid_schema(sample_quiz, patch):
    with pytest.raises(ValidationError):
        QuizSchema.model_validate({**sample_quiz.model_dump(), **patch})


def test_whitespace_is_trimmed():
    quiz = QuizSchema(
        question="  Question? ", correct_answer=" Yes ", distractors=["No", "Maybe", "Never"]
    )
    assert quiz.question == "Question?"
    assert quiz.correct_answer == "Yes"
    assert GenerateQuizRequest(text="  " + "x" * 20 + "\n").text == "x" * 20


@pytest.mark.parametrize("count", [5, 20])
def test_batch_requires_exact_requested_length(sample_batch, count):
    model = quiz_batch_model(count)
    items = [
        sample_batch.questions[0].model_copy(update={"question": f"Concept {index}"})
        for index in range(count)
    ]
    assert len(model(questions=items).questions) == count
    for wrong_items in [items[:-1], [*items, items[0]]]:
        with pytest.raises(ValidationError):
            model(questions=wrong_items)


def test_batch_rejects_normalized_duplicate_questions(sample_batch):
    items = sample_batch.questions.copy()
    items[1] = items[0].model_copy(update={"question": "  " + items[0].question.upper() + "  "})
    with pytest.raises(ValidationError):
        quiz_batch_model(5)(questions=items)
