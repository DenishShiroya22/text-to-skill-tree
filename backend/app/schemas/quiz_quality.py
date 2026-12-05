import re
import unicodedata
from functools import lru_cache
from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, ValidationInfo, create_model, model_validator

from app.schemas.quiz import MAX_QUESTION_COUNT, Difficulty, StrictModel

Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Detail = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Quote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=12, max_length=500)]
OptionId = Literal["A", "B", "C", "D"]
QuestionType = Literal[
    "conceptual", "application", "cause_effect", "comparison", "process", "recall"
]


def normalized(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(re.findall(r"\w+|[^\w\s.!?,;:]", text))


def check_quotes(quotes: list[str], info: ValidationInfo) -> None:
    source = (info.context or {}).get("source")
    if source is not None:
        searchable = " ".join(source.split())
        if any(" ".join(quote.split()) not in searchable for quote in quotes):
            raise ValueError("Each evidence quote must be copied verbatim from the original source")


class Concept(StrictModel):
    name: Short
    objective: Short
    evidence: Quote


class ContentAnalysisSchema(StrictModel):
    source_sufficient: bool
    main_topic: Short
    summary: Detail
    concepts: list[Concept] = Field(max_length=12)
    definitions: list[Short] = Field(max_length=8)
    relationships: list[Short] = Field(max_length=8)
    processes: list[Short] = Field(max_length=8)
    misconceptions: list[Short] = Field(max_length=8)

    @model_validator(mode="after")
    def grounded_concepts(self, info: ValidationInfo) -> Self:
        if self.source_sufficient and not self.concepts:
            raise ValueError(
                "Usable sources require at least one concept with a learning objective"
            )
        for values in (
            [item.name for item in self.concepts],
            [item.objective for item in self.concepts],
        ):
            if len(set(map(normalized, values))) != len(values):
                raise ValueError("Concepts and objectives must be distinct")
        check_quotes([item.evidence for item in self.concepts], info)
        return self


class DraftOption(StrictModel):
    id: OptionId
    text: Short
    rationale: Short


class DraftBody(StrictModel):
    question: Detail
    question_type: QuestionType
    options: list[DraftOption] = Field(min_length=4, max_length=4)
    correct_option_id: OptionId
    explanation: Detail
    takeaway: Short

    @model_validator(mode="after")
    def validate_options(self) -> Self:
        if {option.id for option in self.options} != {"A", "B", "C", "D"}:
            raise ValueError("Provide one option each for A, B, C and D")
        texts = [normalized(option.text) for option in self.options]
        if len(set(texts)) != 4 or any(
            re.match(r"^(all|none) of (the above|these|the options)\b", text) for text in texts
        ):
            raise ValueError("Options must be distinct and cannot use all/none of the above")
        return self


class QuizDraft(DraftBody):
    concept: Short
    learning_objective: Short
    difficulty: Difficulty
    evidence: list[Quote] = Field(min_length=1, max_length=3)


ConceptId = Annotated[int, Field(ge=1, le=12)]


class DraftSelection(DraftBody):
    concept_id: ConceptId
    evidence_ids: list[ConceptId] = Field(min_length=1, max_length=3)

    @model_validator(mode="after")
    def validate_references(self, info: ValidationInfo) -> Self:
        count = (info.context or {}).get("concept_count", 12)
        if max(self.concept_id, *self.evidence_ids) > count:
            raise ValueError("Use only the numbered concepts supplied in the analysis")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("Do not repeat evidence IDs")
        return self

    def hydrate(self, concepts: list[Concept], difficulty: Difficulty) -> QuizDraft:
        chosen = concepts[self.concept_id - 1]
        return QuizDraft(
            **self.model_dump(exclude={"concept_id", "evidence_ids"}),
            concept=chosen.name,
            learning_objective=chosen.objective,
            difficulty=difficulty,
            evidence=[concepts[index - 1].evidence for index in self.evidence_ids],
        )


class DraftSelectionBatch(StrictModel):
    questions: list[DraftSelection] = Field(min_length=1, max_length=MAX_QUESTION_COUNT)

    @model_validator(mode="after")
    def distinct_questions(self) -> Self:
        if len({normalized(item.question) for item in self.questions}) != len(self.questions):
            raise ValueError("Questions must have distinct wording")
        return self


class QuizDraftBatch(StrictModel):
    questions: list[QuizDraft] = Field(min_length=1, max_length=MAX_QUESTION_COUNT)


ReviewIssue = Literal[
    "grounding",
    "objective",
    "distractors",
    "ambiguity",
    "difficulty",
    "explanation",
    "rationales",
    "duplicate",
    "weak_learning_value",
]


class QuestionReview(StrictModel):
    question_number: int = Field(ge=1, le=MAX_QUESTION_COUNT)
    defensible_option_ids: list[OptionId] = Field(max_length=4)
    issues: list[ReviewIssue] = Field(max_length=9)
    repair: Short | None = None

    @model_validator(mode="after")
    def report_issues(self) -> Self:
        if len(set(self.defensible_option_ids)) != len(self.defensible_option_ids):
            raise ValueError("Do not repeat option IDs")
        if (self.issues or len(self.defensible_option_ids) != 1) and not self.repair:
            raise ValueError("Explain what to fix when the question fails")
        return self


class QuizReviewSchema(StrictModel):
    reviews: list[QuestionReview] = Field(min_length=1, max_length=MAX_QUESTION_COUNT)

    @model_validator(mode="after")
    def cover_each_question(self) -> Self:
        if {item.question_number for item in self.reviews} != set(range(1, len(self.reviews) + 1)):
            raise ValueError("Review each question number exactly once")
        return self


class FeedbackReview(StrictModel):
    question_number: int = Field(ge=1, le=MAX_QUESTION_COUNT)
    repair: Short | None


class FeedbackReviewSchema(StrictModel):
    reviews: list[FeedbackReview] = Field(min_length=1, max_length=MAX_QUESTION_COUNT)

    @model_validator(mode="after")
    def cover_each_question(self) -> Self:
        if {item.question_number for item in self.reviews} != set(range(1, len(self.reviews) + 1)):
            raise ValueError("Review each question number exactly once")
        return self


@lru_cache(maxsize=63)
def counted_model[BatchModel: (DraftSelectionBatch, QuizReviewSchema, FeedbackReviewSchema)](
    base: type[BatchModel], count: int
) -> type[BatchModel]:
    name, item = {
        DraftSelectionBatch: ("questions", DraftSelection),
        QuizReviewSchema: ("reviews", QuestionReview),
        FeedbackReviewSchema: ("reviews", FeedbackReview),
    }[base]
    return create_model(
        f"{base.__name__}{count}",
        __base__=base,
        **{name: (list[item], Field(min_length=count, max_length=count))},
    )
