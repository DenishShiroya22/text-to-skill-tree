import re
from typing import Annotated, Self
from uuid import UUID

from pydantic import Field, StringConstraints, ValidationInfo, model_validator

from app.personas import PersonaId
from app.schemas.quiz import (
    MAX_QUESTION_COUNT,
    MIN_QUESTION_COUNT,
    Difficulty,
    EducationalText,
    StrictModel,
)


class GenerateLessonRequest(StrictModel):
    text: EducationalText
    persona: PersonaId = "gen_z_tutor"


class GenerateLessonQuizRequest(StrictModel):
    question_count: int = Field(default=5, ge=MIN_QUESTION_COUNT, le=MAX_QUESTION_COUNT)
    difficulty: Difficulty = "medium"


class LessonContent(StrictModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    explanation: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=80,
            max_length=6000,
        ),
    ]
    key_points: list[
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True,
                min_length=1,
                max_length=500,
            ),
        ]
    ] = Field(
        min_length=3,
        max_length=5,
        description=(
            "3–5 distinct takeaways supported by explicit statements in the supplied source. "
            "Do not add broader facts, applications or background knowledge absent from the source."
        ),
    )
    example: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=20,
            max_length=1500,
        ),
    ]

    @model_validator(mode="after")
    def unique_key_points(self) -> Self:
        normalized = [" ".join(item.split()).casefold() for item in self.key_points]
        if len(normalized) != len(set(normalized)):
            raise ValueError("Key points must be distinct")
        return self

    def as_quiz_source(self) -> str:
        return (
            f"Title: {self.title}\nExplanation: {self.explanation}\nKey points:\n"
            + "\n".join(f"- {point}" for point in self.key_points)
            + f"\nIllustrative example: {self.example}"
        )


class LessonSchema(LessonContent):
    source_sufficient: bool = Field(
        description=(
            "True only if the source contains enough usable educational facts to teach. "
            "For unrelated, unintelligible or insufficient input, set false; do not invent a topic."
        )
    )

    @model_validator(mode="after")
    def teaching_style(self, info: ValidationInfo) -> Self:
        if not self.source_sufficient:
            return self
        persona = (info.context or {}).get("persona")
        if persona == "gen_z_tutor" and not re.search(
            r"\b(you|your)\b",
            self.explanation,
            flags=re.IGNORECASE,
        ):
            raise ValueError("Address the learner directly using you/your in the explanation")
        if persona == "socratic_professor" and (
            "?" not in self.explanation or len(self.explanation.split("?", 1)[-1].split()) < 8
        ):
            raise ValueError("Include a guiding question followed by a substantive explanation")
        return self


class LessonResponse(LessonContent):
    lesson_id: UUID
    persona: PersonaId
