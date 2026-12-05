from functools import lru_cache
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, create_model, model_validator

MIN_TEXT_LENGTH = 20
MAX_TEXT_LENGTH = 12000
MIN_QUESTION_COUNT = 5
MAX_QUESTION_COUNT = 20
Difficulty = Literal["easy", "medium", "hard"]
NonemptyText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]
EducationalText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=MIN_TEXT_LENGTH, max_length=MAX_TEXT_LENGTH
    ),
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class GenerateSingleQuizRequest(StrictModel):
    text: EducationalText
    difficulty: Difficulty = "medium"


class GenerateQuizRequest(GenerateSingleQuizRequest):
    question_count: int = Field(default=5, ge=MIN_QUESTION_COUNT, le=MAX_QUESTION_COUNT)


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


class QuizBatchSchema(StrictModel):
    questions: list[QuizSchema] = Field(
        min_length=MIN_QUESTION_COUNT, max_length=MAX_QUESTION_COUNT
    )

    @model_validator(mode="after")
    def distinct_questions(self) -> Self:
        normalized = [" ".join(item.question.split()).casefold() for item in self.questions]
        if len(normalized) != len(set(normalized)):
            raise ValueError("Questions must be distinct ignoring case and whitespace")
        return self


@lru_cache(maxsize=16)
def quiz_batch_model(question_count: int) -> type[QuizBatchSchema]:
    if not MIN_QUESTION_COUNT <= question_count <= MAX_QUESTION_COUNT:
        raise ValueError("Question count must be between 5 and 20")
    return create_model(
        f"QuizBatch{question_count}",
        __base__=QuizBatchSchema,
        questions=(list[QuizSchema], Field(min_length=question_count, max_length=question_count)),
    )


class QuizResponse(BaseModel):
    quiz_id: UUID
    question: str
    options: list[QuizOption] = Field(min_length=4, max_length=4)
    difficulty: Difficulty | None = None
    assessment_id: UUID | None = None


class QuizSetResponse(BaseModel):
    questions: list[QuizResponse] = Field(
        min_length=MIN_QUESTION_COUNT, max_length=MAX_QUESTION_COUNT
    )
    assessment_id: UUID | None = None


class SubmitAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quiz_id: UUID
    selected_option_id: UUID


class SubmitAnswerResponse(BaseModel):
    is_correct: bool
    correct_option_id: UUID
    message: str
    explanation: str | None = None
    selected_option_rationale: str | None = None
    takeaway: str | None = None
    concept: str | None = None
    cognitive_level: str | None = None
    category: str | None = None
    misconception: str | None = None
    selected_answer: str | None = None
    correct_answer: str | None = None
