from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.quiz import Difficulty, StrictModel


class PerformanceGroup(BaseModel):
    name: str
    total: int
    answered: int
    correct: int
    incorrect: int
    percentage: float
    evidence: Literal[
        "Demonstrated understanding",
        "Needs additional practice",
        "Insufficient assessment evidence",
    ]


class AssessmentSummary(BaseModel):
    assessment_id: UUID
    total: int
    answered: int
    correct: int
    incorrect: int
    percentage: float
    complete: bool
    by_concept: list[PerformanceGroup]
    by_cognitive_level: list[PerformanceGroup]
    by_category: list[PerformanceGroup]
    misconceptions: list[str]
    suggested_topics: list[str]
    review_notes: list[str] = Field(default_factory=list)


class PracticeRequest(StrictModel):
    question_count: int = Field(default=5, ge=5, le=20)
    difficulty: Difficulty = "medium"
