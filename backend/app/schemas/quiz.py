from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

MIN_TEXT_LENGTH = 20
MAX_TEXT_LENGTH = 12000
NonemptyText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class GenerateQuizRequest(StrictModel):
    text: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=MIN_TEXT_LENGTH,
            max_length=MAX_TEXT_LENGTH,
        ),
    ]


class QuizSchema(StrictModel):
    question: NonemptyText
    correct_answer: NonemptyText
    distractors: list[NonemptyText] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def distinct_answers(self) -> Self:
        normalized = [
            " ".join(answer.split()).casefold()
            for answer in [self.correct_answer, *self.distractors]
        ]
        if len(set(normalized)) != 4:
            raise ValueError("All four answers must be distinct ignoring case and whitespace")
        return self


class QuizOption(BaseModel):
    id: UUID
    text: str


class QuizResponse(BaseModel):
    quiz_id: UUID
    question: str
    options: list[QuizOption] = Field(min_length=4, max_length=4)


class SubmitAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quiz_id: UUID
    selected_option_id: UUID


class SubmitAnswerResponse(BaseModel):
    is_correct: bool
    correct_option_id: UUID
    message: str
