import re
import unicodedata
from collections import Counter
from copy import deepcopy
from functools import lru_cache
from typing import Annotated, Literal, Self

from pydantic import (
    Field,
    StringConstraints,
    ValidationInfo,
    create_model,
    field_validator,
    model_validator,
)

from app.schemas.quiz import MAX_QUESTION_COUNT, Difficulty, StrictModel

Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Detail = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Quote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=12, max_length=500)]
OptionId = Literal["A", "B", "C", "D"]
CognitiveLevel = Literal["remember", "understand", "apply", "analyze"]
QuestionType = Literal[
    "conceptual", "application", "cause_effect", "comparison", "process", "recall"
]


def normalized(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(re.findall(r"\w+|[^\w\s.!?,;:]", text))


def normalize_evidence(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(
        str.maketrans(
            {
                "’": "'",
                "‘": "'",
                "“": '"',
                "”": '"',
                "‑": "-",
                "–": "-",
            }
        )
    )
    return " ".join(text.split())


def check_quotes(quotes: list[str], info: ValidationInfo) -> None:
    source = (info.context or {}).get("source")
    if source is not None:
        searchable = normalize_evidence(source)
        if any(normalize_evidence(quote) not in searchable for quote in quotes):
            raise ValueError("Each evidence quote must be copied verbatim from the original source")


class Concept(StrictModel):
    name: Short
    objective: Short
    evidence: Quote
    importance: int = Field(default=3, ge=1, le=5)
    role: Literal["core", "supporting"] = "core"


class ContentAnalysisSchema(StrictModel):
    source_sufficient: bool
    main_topic: Short
    summary: Detail
    concepts: list[Concept] = Field(max_length=12)
    definitions: list[Short] = Field(max_length=8)
    relationships: list[Short] = Field(max_length=8)
    processes: list[Short] = Field(max_length=8)
    misconceptions: list[Short] = Field(max_length=20)
    comparisons: list[Short] = Field(default_factory=list, max_length=8)
    applications: list[Short] = Field(default_factory=list, max_length=8)
    unresolved_claims: list[Short] = Field(default_factory=list, max_length=8)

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
    misconception: Short | None = None
    selection_reason: Short | None = None


class AnswerContent(StrictModel):
    question: Detail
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


class DraftBody(AnswerContent):
    question_type: QuestionType


class PlannedOption(DraftOption):
    misconception: Short | None = Field(
        description="A concrete misconception for every wrong option; null for the correct option."
    )
    selection_reason: Short | None = Field(
        description="Why a learner might choose a wrong option; null for the correct option."
    )


class PlannedDraft(AnswerContent):
    plan_id: int = Field(ge=1, le=MAX_QUESTION_COUNT)
    options: list[PlannedOption] = Field(min_length=4, max_length=4)

    @model_validator(mode="after")
    def plan_and_distractors(self, info: ValidationInfo) -> Self:
        plans = (info.context or {}).get("plans")
        if plans is not None and self.plan_id not in plans:
            raise ValueError("Use a plan requested by the application")
        if any(
            not option.misconception or not option.selection_reason
            for option in self.options
            if option.id != self.correct_option_id
        ):
            raise ValueError("Each distractor needs a misconception and selection reason")
        return self


class PlannedDraftBatch(StrictModel):
    questions: list[PlannedDraft] = Field(min_length=1, max_length=MAX_QUESTION_COUNT)

    @model_validator(mode="after")
    def exact_plans(self, info: ValidationInfo) -> Self:
        plans = (info.context or {}).get("plans")
        if plans is not None and {question.plan_id for question in self.questions} != set(plans):
            raise ValueError("Generate each requested plan exactly once")
        if len({question.plan_id for question in self.questions}) != len(self.questions):
            raise ValueError("Do not repeat plan IDs")
        return self


class QuizDraft(DraftBody):
    concept: Short
    learning_objective: Short
    difficulty: Difficulty
    evidence: list[Quote] = Field(min_length=1, max_length=3)
    cognitive_level: CognitiveLevel = "understand"
    inference: Short | None = None
    plan_id: int | None = None


ConceptId = Annotated[int, Field(ge=1, le=12)]


class DraftSelection(DraftBody):
    plan_id: int = Field(ge=1, le=MAX_QUESTION_COUNT)
    concept_id: ConceptId
    evidence_ids: list[ConceptId] = Field(min_length=1, max_length=3)

    @model_validator(mode="after")
    def validate_references(self, info: ValidationInfo) -> Self:
        count = (info.context or {}).get("concept_count", 12)
        if max(self.concept_id, *self.evidence_ids) > count:
            raise ValueError("Use only the numbered concepts supplied in the analysis")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("Do not repeat evidence IDs")
        plans = (info.context or {}).get("plans")
        if plans is not None:
            plan = plans.get(self.plan_id)
            if plan is None or self.concept_id != plan.concept_id:
                raise ValueError("Use the requested plan and its concept")
            if self.question_type != plan.question_type or self.evidence_ids != plan.evidence_ids:
                raise ValueError("Follow the plan's category and evidence references")
            for option in self.options:
                if option.id != self.correct_option_id and (
                    not option.misconception or not option.selection_reason
                ):
                    raise ValueError("Each distractor needs a misconception and selection reason")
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
    def distinct_questions(self, info: ValidationInfo) -> Self:
        if len({normalized(item.question) for item in self.questions}) != len(self.questions):
            raise ValueError("Questions must have distinct wording")
        plans = (info.context or {}).get("plans")
        if plans is not None and {item.plan_id for item in self.questions} != set(plans):
            raise ValueError("Generate each requested plan exactly once")
        return self


class QuizDraftBatch(StrictModel):
    questions: list[QuizDraft] = Field(min_length=1, max_length=MAX_QUESTION_COUNT)
    analysis: ContentAnalysisSchema | None = None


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
    "leakage",
    "cognitive_level",
]


class QualityScores(StrictModel):
    correctness: int = Field(ge=0, le=5)
    grounding: int = Field(ge=0, le=5)
    distractors: int = Field(ge=0, le=5)
    cognitive_alignment: int = Field(ge=0, le=5)
    difficulty_alignment: int = Field(ge=0, le=5)
    clarity: int = Field(ge=0, le=5)
    educational_value: int = Field(ge=0, le=5)

    @property
    def weighted(self) -> float:
        weights = (20, 15, 20, 15, 10, 10, 10)
        return sum(
            value * weight / 5
            for value, weight in zip(self.model_dump().values(), weights, strict=True)
        )


class OptionCheck(StrictModel):
    id: OptionId
    verdict: Literal["entailed", "contradicted", "underdetermined"]
    reason: Short
    evidence_quote: Quote | None
    missing_assumptions: list[Short] = Field(max_length=8)

    @model_validator(mode="after")
    def check_evidence(self, info: ValidationInfo) -> Self:
        if self.evidence_quote:
            check_quotes([self.evidence_quote], info)
        return self


class QuestionReview(StrictModel):
    question_number: int = Field(ge=1, le=MAX_QUESTION_COUNT)
    defensible_option_ids: list[OptionId] = Field(max_length=4)
    issues: list[ReviewIssue] = Field(max_length=11)
    repair: Detail | None = None
    justification: Detail = Field(
        description="Describe the task operation and source support before classifying it."
    )
    actual_cognitive_level: CognitiveLevel = Field(
        description=(
            "Classify the operation required: remember retrieves a standalone fact; understand "
            "explains a cause or relationship; apply uses a rule in a concrete new case; "
            "analyze diagnoses interacting factors. A source-grounded answer is not automatically "
            "remember: every valid answer must be source-grounded."
        )
    )
    actual_difficulty: Difficulty = Field(
        description=(
            "Easy is recall or direct comprehension of one relationship; medium connects facts "
            "in an explanation, comparison or short transfer; hard requires multiple connected "
            "reasoning steps. Judge task complexity separately from cognitive type and familiarity."
        )
    )
    scores: QualityScores
    option_checks: list[OptionCheck] = Field(min_length=4, max_length=4)

    @model_validator(mode="after")
    def report_issues(self) -> Self:
        if {item.id for item in self.option_checks} != {"A", "B", "C", "D"}:
            raise ValueError("Audit every option exactly once")
        if len(set(self.defensible_option_ids)) != len(self.defensible_option_ids):
            raise ValueError("Do not repeat option IDs")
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
    repair: Detail | None
    answer_supported: bool
    claims_supported: bool
    evidence_quote: Quote | None

    @model_validator(mode="after")
    def validate_support(self, info: ValidationInfo) -> Self:
        if self.evidence_quote:
            check_quotes([self.evidence_quote], info)
        return self


class PlannedQuestion(StrictModel):
    plan_id: int = Field(ge=1, le=MAX_QUESTION_COUNT)
    concept_id: ConceptId
    learning_objective: Short
    question_type: QuestionType
    cognitive_level: CognitiveLevel
    evidence_ids: list[ConceptId] = Field(min_length=1, max_length=3)
    expected_reasoning: Short
    misconceptions: list[Short] = Field(min_length=1, max_length=3)


class AssessmentBlueprint(ContentAnalysisSchema):
    supported_question_count: int = Field(ge=0, le=MAX_QUESTION_COUNT)
    planned_questions: list[PlannedQuestion] = Field(max_length=MAX_QUESTION_COUNT)
    adaptation_reason: Short | None = Field(
        description="Explain source limitations if deviating from cognitive_slots; otherwise null."
    )

    @model_validator(mode="after")
    def valid_plan(self, info: ValidationInfo) -> Self:
        count = (info.context or {}).get("count")
        if not self.source_sufficient or (count and self.supported_question_count < count):
            return self
        if count and len(self.planned_questions) != count:
            raise ValueError("Plan exactly the requested number of meaningful questions")
        targets = (info.context or {}).get("targets")
        actual = Counter(question.cognitive_level for question in self.planned_questions)
        if (
            targets
            and any(actual[level] != value for level, value in targets.items())
            and not self.adaptation_reason
        ):
            raise ValueError(
                "Explain why the source cannot support the target cognitive allocation"
            )
        if {q.plan_id for q in self.planned_questions} != set(
            range(1, len(self.planned_questions) + 1)
        ):
            raise ValueError("Number plans consecutively without repeats")
        signatures = set()
        for question in self.planned_questions:
            if max(question.concept_id, *question.evidence_ids) > len(self.concepts):
                raise ValueError("Plan references an unknown concept or evidence")
            if len(set(question.evidence_ids)) != len(question.evidence_ids):
                raise ValueError("Plan evidence IDs must be unique")
            signature = normalized(question.learning_objective)
            if signature in signatures:
                raise ValueError("Do not plan multiple questions on the same learning objective")
            signatures.add(signature)
            focus = (info.context or {}).get("focus")
            if focus and normalized(self.concepts[question.concept_id - 1].name) not in {
                normalized(name) for name in focus
            }:
                raise ValueError("Target only the weak concepts supplied by the application")
        return self


class IndexedConcept(StrictModel):
    name: Short
    objective: Short
    evidence_id: int = Field(ge=1)
    importance: int = Field(default=3, ge=1, le=5)
    role: Literal["core", "supporting"] = "core"


class _IndexedPlan(StrictModel):
    @field_validator("question_type", mode="before", check_fields=False)
    @classmethod
    def category_label(cls, value):
        aliases = {
            "understand": "conceptual",
            "understanding": "conceptual",
            "conceptual_understanding": "conceptual",
            "apply": "application",
            "analysis": "application",
            "analyze": "application",
            "cause_and_effect": "cause_effect",
            "cause-and-effect": "cause_effect",
            "cause/effect": "cause_effect",
            "compare": "comparison",
            "remember": "recall",
            "remembering": "recall",
            "sequencing": "process",
        }
        return aliases.get(value, value) if isinstance(value, str) else value


IndexedPlan = create_model(
    "IndexedPlan",
    __base__=_IndexedPlan,
    **{
        name: (field.annotation, deepcopy(field))
        for name, field in PlannedQuestion.model_fields.items()
        if name != "evidence_ids"
    },
)


class _EvidenceBlueprint(StrictModel):
    def hydrate(self, context):
        data = self.model_dump()
        passages = context.get("passages", [])
        concepts = []
        for item in data["concepts"]:
            index = item.pop("evidence_id")
            if not 1 <= index <= len(passages):
                raise ValueError("Use an evidence passage ID supplied by the application")
            concepts.append({**item, "evidence": passages[index - 1]})
        data["concepts"] = concepts
        for plan in data["planned_questions"]:
            # Each task starts from its primary concept's exact evidence. Full
            # source context remains available to drafting and independent review.
            plan["evidence_ids"] = [plan["concept_id"]]
        return AssessmentBlueprint.model_validate(data, context=context)

    @model_validator(mode="after")
    def validate_references(self, info: ValidationInfo) -> Self:
        self.hydrate(info.context or {})
        return self


# Same blueprint contract, but the provider selects exact passages by ID rather
# than copying/paraphrasing quotes. The hydrated model retains all prior checks.
EvidenceBlueprint = create_model(
    "EvidenceBlueprint",
    __base__=_EvidenceBlueprint,
    **{
        name: (field.annotation, deepcopy(field))
        for name, field in AssessmentBlueprint.model_fields.items()
        if name not in {"concepts", "planned_questions"}
    },
    concepts=(list[IndexedConcept], Field(max_length=12)),
    planned_questions=(list[IndexedPlan], Field(max_length=MAX_QUESTION_COUNT)),
)


class FeedbackReviewSchema(StrictModel):
    reviews: list[FeedbackReview] = Field(min_length=1, max_length=MAX_QUESTION_COUNT)

    @model_validator(mode="after")
    def cover_each_question(self) -> Self:
        if {item.question_number for item in self.reviews} != set(range(1, len(self.reviews) + 1)):
            raise ValueError("Review each question number exactly once")
        return self


class _ReferencedEvidence(StrictModel):
    """Typed sentence IDs on the wire, exact source quotes in the validated model."""

    @classmethod
    def model_json_schema(cls, *args, **kwargs):
        schema = super().model_json_schema(*args, **kwargs)

        def rewrite(node):
            if isinstance(node, dict):
                fields = node.get("properties", {})
                if "evidence_quote" in fields:
                    fields.pop("evidence_quote")
                    fields["evidence_id"] = {
                        "anyOf": [{"type": "integer", "minimum": 1}, {"type": "null"}],
                        "description": "Exact original_notes sentence ID; null if unsupported.",
                    }
                    node["required"] = [
                        "evidence_id" if key == "evidence_quote" else key
                        for key in node.get("required", [])
                    ]
                for value in node.values():
                    rewrite(value)
            elif isinstance(node, list):
                for value in node:
                    rewrite(value)

        rewrite(schema)
        return schema

    @model_validator(mode="before")
    @classmethod
    def resolve_evidence(cls, data, info: ValidationInfo):
        if not isinstance(data, dict) or not isinstance(data.get("reviews"), list):
            return data
        data = deepcopy(data)
        passages = (info.context or {}).get("passages", [])
        for review in data["reviews"]:
            if not isinstance(review, dict):
                continue
            checks = review.get("option_checks", [review])
            if not isinstance(checks, list):
                continue
            for check in checks:
                if not isinstance(check, dict) or "evidence_id" not in check:
                    continue
                index = check.pop("evidence_id")
                if index is not None and (
                    type(index) is not int or not 1 <= index <= len(passages)
                ):
                    raise ValueError("Use an evidence passage ID supplied by the application")
                check["evidence_quote"] = passages[index - 1] if index is not None else None
        return data


class ReferencedQuizReview(_ReferencedEvidence, QuizReviewSchema):
    pass


class ReferencedFeedbackReview(_ReferencedEvidence, FeedbackReviewSchema):
    pass


@lru_cache(maxsize=84)
def counted_model[
    BatchModel: (
        DraftSelectionBatch,
        PlannedDraftBatch,
        QuizReviewSchema,
        FeedbackReviewSchema,
        ReferencedQuizReview,
        ReferencedFeedbackReview,
    )
](base: type[BatchModel], count: int) -> type[BatchModel]:
    name, item = {
        DraftSelectionBatch: ("questions", DraftSelection),
        PlannedDraftBatch: ("questions", PlannedDraft),
        QuizReviewSchema: ("reviews", QuestionReview),
        FeedbackReviewSchema: ("reviews", FeedbackReview),
        ReferencedQuizReview: ("reviews", QuestionReview),
        ReferencedFeedbackReview: ("reviews", FeedbackReview),
    }[base]
    return create_model(
        f"{base.__name__}{count}",
        __base__=base,
        **{name: (list[item], Field(min_length=count, max_length=count))},
    )
