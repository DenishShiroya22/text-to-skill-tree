import pytest
from pydantic import ValidationError

from app.schemas.quiz import GenerateQuizRequest, QuizSchema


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
